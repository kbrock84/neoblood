#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <poll.h>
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

// A workspace owns isolated Blood jobs.
// Keep its cwd pinned even if the user switches trees before the next poll.
enum { MAX_WIRES = 12 };
struct wire { uint64_t id; pid_t pid; int fd; };
static struct { int root; char profile[65]; struct wire jobs[MAX_WIRES]; } workers[32];
static uint64_t active;
void nb_select_worker(uint64_t slot) {
    if (slot < 32) active = slot;
}

// Keep only a profile name in a workspace slot. Programs and arguments stay
// in the user's settings, and the editor itself never changes its environment.
int nb_tool_profile(const unsigned char *name, size_t len) {
    if (len >= sizeof workers[active].profile) return -1;
    if (len) memcpy(workers[active].profile,name,len);
    workers[active].profile[len] = 0;
    return 0;
}

static struct wire *lookup(uint64_t id) {
    for (int i=0; i<MAX_WIRES; i++) {
        struct wire *w = &workers[active].jobs[i];
        if (w->pid && w->id == id) return w;
    }
    return NULL;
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

static int self_binary(char path[PATH_MAX]) {
#ifdef __APPLE__
    char executable[PATH_MAX];
    uint32_t size = sizeof executable;
    if (_NSGetExecutablePath(executable,&size) || !realpath(executable,path)) return -1;
#else
    ssize_t n = readlink("/proc/self/exe",path,PATH_MAX);
    if (n <= 0 || n >= PATH_MAX) return -1;
    path[n] = 0;
#endif
    return 0;
}

static int running_editor(char path[PATH_MAX]) {
#ifdef __APPLE__
    return self_binary(path);
#else
    // Keep using this build even if make replaces its directory entry.
    strcpy(path,"/proc/self/exe");
    return 0;
#endif
}

static int sibling(char path[PATH_MAX], const char *name) {
    if (self_binary(path)) return -1;
    char *base = strrchr(path,'/') + 1;
    if (strlen(name) >= PATH_MAX - (size_t)(base-path)) return -1;
    strcpy(base,name);
    return 0;
}

// Only the adapter and runner inherit this PATH. Never search the project
// being edited for tools, even when the editor was started via a symlink.
static void use_tools(void) {
    if (setenv("NEOBLOOD_TOOL_PROFILE",workers[active].profile,1)) _exit(126);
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

// Only called in child processes. Use the same installed binary as the editor.
static void interactive_job(const char *kind, const char *action) {
    char path[PATH_MAX];
    if (running_editor(path)) _exit(126);
    use_tools();
    execl(path,path,kind,action,(char *)NULL);
    _exit(126);
}

void nb_cloud(const char *action) {
    const char *keys[] = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                          "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"};
    for (size_t i=0; i<sizeof keys/sizeof keys[0]; i++) unsetenv(keys[i]);
    if (setenv("GIT_TERMINAL_PROMPT","0",1)) _exit(126);
    interactive_job("--cloud-job",action);
}

void nb_flush_tty(void) { tcflush(STDIN_FILENO,TCIFLUSH); }

int nb_job_ready(int timeout) {
    struct pollfd p = { .fd = 0, .events = POLLIN };
    int result;
    do result = poll(&p,1,timeout); while (result<0 && errno==EINTR);
    return result;
}

int nb_start(void) {
    if (!workers[active].root) {
        int fd = open(".",O_RDONLY|O_CLOEXEC|O_DIRECTORY);
        if (fd < 0) return -1;
        workers[active].root = fd+1;
    }
    return 0;
}

static struct wire *launch_wire(uint64_t id,const unsigned char *profile,size_t len) {
    int pair[2];
    struct wire *w = NULL;
    for (int i=0; i<MAX_WIRES; i++)
        if (!workers[active].jobs[i].pid) { w = &workers[active].jobs[i]; break; }
    if (!w || !workers[active].root) return NULL;
    char path[PATH_MAX];
    if (!id || running_editor(path)) return NULL;
    if (socketpair(AF_UNIX,SOCK_STREAM,0,pair)) return NULL;
    if (fcntl(pair[0],F_SETFD,FD_CLOEXEC) || fcntl(pair[1],F_SETFD,FD_CLOEXEC)) {
        close(pair[0]); close(pair[1]); return NULL;
    }
    pid_t parent = getpid();
    pid_t child = fork();
    if (!child) {
        if (setpgid(0,0) || fchdir(workers[active].root-1)) _exit(125);
#ifndef __APPLE__
        if (prctl(PR_SET_PDEATHSIG,SIGTERM)) _exit(125);
#endif
        if (getppid() != parent) _exit(125);
        if (dup2(pair[1],0)<0 || dup2(pair[1],1)<0) _exit(126);
        int log = open("/dev/null",O_WRONLY);
        if (log<0 || dup2(log,2)<0) _exit(126);
        close_extra();
        // In the forked child only, use the profile captured on enqueue.
        if (nb_tool_profile(profile,len)) _exit(126);
        use_tools();
        execl(path,path,"--adapter-job",(char *)NULL);
        _exit(127);
    }
    close(pair[1]);
    if (child < 0) { close(pair[0]); return NULL; }
    setpgid(child,child);
    *w = (struct wire){ id,child,pair[0] };
    return w;
}

int nb_send(uint64_t id,const unsigned char *p,size_t n,const unsigned char *profile,size_t len) {
    struct wire *w = lookup(id);
    if (!w && !(w=launch_wire(id,profile,len))) return -1;
    ssize_t wrote = send(w->fd,p,n,MSG_NOSIGNAL|MSG_DONTWAIT);
    if (wrote < 0 && (errno==EINTR || errno==EAGAIN)) return 0;
    return (int)wrote;
}

int nb_receive(uint64_t id,unsigned char *p,size_t n) {
    struct wire *w = lookup(id);
    if (!w) return 0;
    ssize_t got = recv(w->fd,p,n,MSG_DONTWAIT);
    if (got < 0 && (errno==EINTR || errno==EAGAIN)) return 0;
    return got > 0 ? (int)got : -1;
}

void nb_finish(uint64_t id) {
    struct wire *w = lookup(id);
    if (!w) return;
    pid_t child = w->pid;
    close(w->fd);
    w->pid = 0;
    // Native jobs own their process group. Stop remaining helpers before reap.
    kill(-child,SIGKILL);
    while (waitpid(child,NULL,0)<0 && errno==EINTR) {}
}

void nb_stop(void) {
    // Give all workers EOF together. Braki uses it to cancel processes
    // outside our group. Bound the grace period across this whole workspace.
    struct pollfd pending[MAX_WIRES];
    int count = 0;
    for (int i=0; i<MAX_WIRES; i++) {
        struct wire *w = &workers[active].jobs[i];
        if (!w->pid) continue;
        shutdown(w->fd,SHUT_WR);
        pending[count++] = (struct pollfd){ .fd=w->fd };
    }
    for (int attempt=0; count && attempt<100; attempt++) {
        if (poll(pending,count,5)<=0) continue;
        for (int i=count-1; i>=0; i--)
            if (pending[i].revents) pending[i] = pending[--count];
    }
    for (int i=0; i<MAX_WIRES; i++) {
        struct wire *w = &workers[active].jobs[i];
        if (w->pid) nb_finish(w->id);
    }
    if (workers[active].root) close(workers[active].root-1);
    workers[active].root = 0;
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
        interactive_job("--braki-job",file);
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
