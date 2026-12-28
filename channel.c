#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef __APPLE__
#include <mach-o/dyld.h>
#else
#include <sys/prctl.h>
#endif
#include <sys/socket.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

// One private, nonblocking channel per editor. Only an explicit command
// can start the installed adapter next to the executable.
static pid_t child = -1;
static int channel = -1;

static int sibling(char path[PATH_MAX], const char *name) {
#ifdef __APPLE__
    char executable[PATH_MAX];
    uint32_t size = sizeof executable;
    if (_NSGetExecutablePath(executable,&size) || !realpath(executable,path)) return -1;
#else
    ssize_t n = readlink("/proc/self/exe",path,PATH_MAX);
    if (n <= 0 || n >= PATH_MAX) return -1;
    path[n] = 0;
#endif
    char *base = strrchr(path,'/') + 1;
    if (strlen(name) >= PATH_MAX - (size_t)(base-path)) return -1;
    strcpy(base,name);
    return 0;
}

// Only the adapter and runner inherit this PATH. Never search the project
// being edited for tools, even when the editor was started via a symlink.
static void use_tools(void) {
    char bin[PATH_MAX], *path;
    const char *system = getenv("NEOBLOOD_SYSTEM_TOOLS");
    if ((system && !strcmp(system,"1")) || sibling(bin,".blood/bin") ||
        strchr(bin,':') || access(bin,X_OK)) return;
    const char *old = getenv("PATH");
    if (asprintf(&path,"%s:%s",bin,old && *old ? old : "/usr/bin:/bin") < 0) _exit(126);
    if (setenv("PATH",path,1)) _exit(126);
    free(path);
}

static void close_extra(void) {
#ifdef __APPLE__
    for (int fd = getdtablesize()-1; fd >= 3; --fd) close(fd);
#else
    close_range(3,~0U,0);
#endif
}

int nb_start(void) {
    int pair[2];
    if (channel >= 0) return 0;
    char path[PATH_MAX];
    if (sibling(path,"adapters/main.py")) return -1;
    if (access(path,R_OK) || socketpair(AF_UNIX,SOCK_STREAM,0,pair)) return -1;
    if (fcntl(pair[0],F_SETFD,FD_CLOEXEC) || fcntl(pair[1],F_SETFD,FD_CLOEXEC)) {
        close(pair[0]); close(pair[1]); return -1;
    }
    pid_t parent = getpid();
    child = fork();
    if (!child) {
        setpgid(0,0);
#ifndef __APPLE__
        if (prctl(PR_SET_PDEATHSIG,SIGTERM)) _exit(125);
#endif
        if (getppid() != parent) _exit(125);
        if (dup2(pair[1],0)<0 || dup2(pair[1],1)<0) _exit(126);
        int log = open("/dev/null",O_WRONLY);
        if (log<0 || dup2(log,2)<0) _exit(126);
        close_extra();
        use_tools();
        const char *python = "/usr/bin/python3";
#ifdef __APPLE__
        const char *configured = getenv("NEOBLOOD_PYTHON");
        if (configured && *configured == '/') python = configured;
        else if (!access("/opt/homebrew/bin/python3",X_OK)) python = "/opt/homebrew/bin/python3";
#endif
        execl(python,python,"-I","-u",path,(char*)NULL);
        _exit(127);
    }
    close(pair[1]);
    if (child < 0) { close(pair[0]); return -1; }
    setpgid(child,child);
    channel = pair[0];
    return 0;
}

int nb_send(const unsigned char *p,size_t n) {
    ssize_t wrote = send(channel,p,n,MSG_NOSIGNAL|MSG_DONTWAIT);
    if (wrote < 0 && (errno==EINTR || errno==EAGAIN)) return 0;
    return (int)wrote;
}

int nb_receive(unsigned char *p,size_t n) {
    ssize_t got = recv(channel,p,n,MSG_DONTWAIT);
    if (got < 0 && (errno==EINTR || errno==EAGAIN)) return 0;
    return got > 0 ? (int)got : -1;
}

void nb_stop(void) {
    if (channel < 0) return;
    close(channel);
    channel = -1;
    for (int i=0;i<100;++i) {
        if (waitpid(child,NULL,WNOHANG)==child) break;
        usleep(5000);
    }
    kill(-child,SIGKILL);
    while (waitpid(child,NULL,0)<0 && errno==EINTR) {}
    child = -1;
}

// The native runner shares the raw terminal, never the editor's private IPC.
// Pass one project-relative argv element, including for names starting with "-".
int nb_braki(const unsigned char *path, size_t len) {
    char file[PATH_MAX] = "./";
    if (!len || len > sizeof file-3 || memchr(path,0,len)) return -1;
    memcpy(file+2,path,len);
    tcflush(STDIN_FILENO,TCIFLUSH);
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (!pid) {
        close_extra();
        use_tools();
        execlp("braki","braki","run",file,"--tui","--agent","gpt",(char *)NULL);
        _exit(errno == ENOENT ? 127 : 126);
    }
    int status;
    while (waitpid(pid,&status,0) < 0) {
        if (errno != EINTR) return -1;
    }
    tcflush(STDIN_FILENO,TCIFLUSH);
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
