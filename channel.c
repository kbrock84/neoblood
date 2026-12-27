#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

// One private, nonblocking channel per editor. Only an explicit command
// can start the installed adapter next to the executable.
static pid_t child = -1;
static int channel = -1;

int nb_start(void) {
    int pair[2];
    if (channel >= 0) return 0;
    char path[PATH_MAX];
    ssize_t n = readlink("/proc/self/exe",path,sizeof path-1);
    if (n <= 0 || n >= (ssize_t)sizeof path-24) return -1;
    path[n] = 0;
    strcpy(strrchr(path,'/')+1,"adapters/main.py");
    if (access(path,R_OK) || socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair)) return -1;
    pid_t parent = getpid();
    child = fork();
    if (!child) {
        setpgid(0,0);
        if (prctl(PR_SET_PDEATHSIG,SIGTERM) || getppid() != parent) _exit(125);
        if (dup2(pair[1],0)<0 || dup2(pair[1],1)<0) _exit(126);
        int log = open("/dev/null",O_WRONLY);
        if (log<0 || dup2(log,2)<0) _exit(126);
        close_range(3,~0U,0);
        execl("/usr/bin/python3","/usr/bin/python3","-I","-u",path,(char*)NULL);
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
        close_range(3,~0U,0);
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
