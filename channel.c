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
#include <sys/stat.h>
#include <sys/file.h>
#include <inttypes.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

// One private, nonblocking channel per open workspace. Only an explicit command
// can start the installed adapter next to the executable.
static pid_t child = -1;
static int channel = -1;

// Selecting a worker for polling never changes the foreground directory.
static struct { pid_t pid; int fd; } workers[32];
static uint64_t active;
void nb_select_worker(uint64_t slot) {
    if (slot >= 32 || active == slot) return;
    workers[active].pid = child;
    workers[active].fd = channel;
    child = workers[slot].pid;
    channel = child > 0 ? workers[slot].fd : -1;
    active = slot;
}

int nb_working_dir(unsigned char *dst, size_t cap) {
    if (!getcwd((char *)dst, cap)) return -1;
    return (int)strlen((char *)dst);
}

// Check directory identity again at selection time. A stale row may have
// been renamed or replaced while the user was deciding.
int nb_enter_tree(const unsigned char *path, size_t len, const unsigned char *key, size_t n) {
    char name[PATH_MAX], resolved[PATH_MAX], identity[80];
    if (!len || len >= sizeof name || path[0] != '/' || memchr(path, 0, len)) return -1;
    memcpy(name, path, len);
    name[len] = 0;
    if (!realpath(name, resolved) || strcmp(name, resolved)) return -1;
    int fd = open(name, O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
    if (fd < 0) return -1;
    struct stat st;
    int result = -1;
    if (!fstat(fd, &st)) {
        int k = snprintf(identity, sizeof identity, "%ju:%ju", (uintmax_t)st.st_dev, (uintmax_t)st.st_ino);
        if (k > 0 && (size_t)k == n && !memcmp(identity, key, n)) result = fchdir(fd);
    }
    close(fd);
    if (!result) setenv("PWD", name, 1);
    return result;
}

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

static const char *python_bin(void) {
    const char *python = "/usr/bin/python3";
#ifdef __APPLE__
    const char *configured = getenv("NEOBLOOD_PYTHON");
    if (configured && *configured == '/') python = configured;
    else if (!access("/opt/homebrew/bin/python3",X_OK)) python = "/opt/homebrew/bin/python3";
#endif
    return python;
}

// Called only in the PTY child. Never resolve the adapter from the open repo.
void nb_cloud(const char *action) {
    char path[PATH_MAX];
    const char *python = python_bin();
    if (!sibling(path,"adapters/cloud.py"))
        execl(python,python,"-I","-u",path,action,(char *)NULL);
    _exit(126);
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
        const char *python = python_bin();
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

// One writer per tree, independent of the file recovery locks. The sessions
// folder is private and is never created inside the project itself.
int nb_history_lock(const unsigned char *raw, size_t len) {
    const char *home = getenv("HOME");
    char path[PATH_MAX];
    if (!home || home[0] != '/' || !len || len >= 96) return -1;
    for (size_t i = 0; i < len; i++)
        if (!(raw[i] >= '0' && raw[i] <= '9') && raw[i] != ':') return -1;
    const char *dirs[] = {".local",".local/share",".local/share/neoblood",".local/share/neoblood/sessions"};
    struct stat st;
    for (int i = 0; i < 4; i++) {
        if (snprintf(path,sizeof path,"%s/%s",home,dirs[i]) >= (int)sizeof path) return -1;
        if (mkdir(path,0700) && errno != EEXIST) return -1;
    }
    if (lstat(path,&st) || !S_ISDIR(st.st_mode) || st.st_uid != geteuid() || (st.st_mode & 0077)) return -1;
    if (snprintf(path,sizeof path,"%s/%s/%.*s.lock",home,dirs[3],(int)len,raw) >= (int)sizeof path) return -1;
    int fd = open(path,O_RDWR|O_CREAT|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK,0600);
    if (fd < 0) return -1;
    if (fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_uid != geteuid() || st.st_nlink != 1 ||
        flock(fd,LOCK_EX|LOCK_NB)) {
        close(fd);
        return -1;
    }
    return fd;
}
