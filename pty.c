// POSIX boundary only. The editor owns rendering, input routing and history.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <unistd.h>
#ifdef __APPLE__
#include <util.h>
#else
#include <pty.h>
#endif

#define PTYS 32
struct shell { int fd; pid_t pid; int eof, writing; };
static struct shell jobs[PTYS + 1];

static struct shell *job(int id) {
    return id > 0 && id <= PTYS && jobs[id].pid ? &jobs[id] : NULL;
}

static int reap(struct shell *s, int flags) {
    int status;
    pid_t rc;
    do rc = waitpid(s->pid, &status, flags); while (rc < 0 && errno == EINTR);
    if (!rc) return 0;
    close(s->fd);
    s->pid = 0;
    if (rc < 0) return -1;
    return -1 - (WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status));
}

void nb_pty_stop(int id) {
    struct shell *s = job(id);
    if (!s) return;
    pid_t fg = tcgetpgrp(s->fd);
    if (fg > 0 && fg != getpgrp()) kill(-fg, SIGHUP);
    kill(-s->pid, SIGHUP);
    kill(s->pid, SIGHUP);
    for (int i = 0; i < 10; ++i) {
        if (reap(s, WNOHANG)) return;
        usleep(1000);
    }
    kill(-s->pid, SIGKILL);
    kill(s->pid, SIGKILL);
    reap(s, 0);
}

void nb_pty_shutdown(void) {
    for (int id = 1; id <= PTYS; ++id) nb_pty_stop(id);
}

extern void nb_cloud(const char *action);

int nb_pty_open(const char *cmd, size_t len, int cols, int rows, int cloud) {
    int id = 1;
    while (id <= PTYS && job(id)) ++id;
    if (id > PTYS || len > 4096 || (len && memchr(cmd, 0, len))) return -1;
    struct winsize size = {.ws_row = rows, .ws_col = cols};
    int fd;
    pid_t pid = forkpty(&fd, NULL, NULL, &size);
    if (pid < 0) return -1;
    if (!pid) {
#ifdef __APPLE__
        for (int i = getdtablesize()-1; i >= 3; --i) close(i);
#else
        if (close_range(3, ~0U, 0)) {
            for (int i = getdtablesize()-1; i >= 3; --i) close(i);
        }
#endif
        sigset_t mask;
        sigemptyset(&mask);
        sigprocmask(SIG_SETMASK, &mask, NULL);
        for (int i = 1; i < NSIG; ++i) signal(i, SIG_DFL);
        const char *shell = getenv("SHELL");
        if (!shell || *shell != '/') shell = "/bin/sh";
        shell = strdup(shell);
        if (!shell) _exit(126);
        setenv("TERM", "xterm-256color", 1);
        setenv("COLORTERM", "truecolor", 1);
        setenv("TERM_PROGRAM", "neoblood", 1);
        unsetenv("TERM_PROGRAM_VERSION");
        unsetenv("TMUX");
        unsetenv("TMUX_PANE");
        unsetenv("KITTY_WINDOW_ID");
        unsetenv("WT_SESSION");
        unsetenv("COLUMNS");
        unsetenv("LINES");
        char *cwd = getcwd(NULL, 0);
        if (cwd) setenv("PWD", cwd, 1);
        if (len) {
            char command[4097];
            memcpy(command, cmd, len);
            command[len] = 0;
            if (cloud) nb_cloud(command);
            else execl(shell, shell, "-c", command, (char *)NULL);
        } else execl(shell, shell, "-i", (char *)NULL);
        _exit(127);
    }
    jobs[id] = (struct shell){.fd = fd, .pid = pid};
    if (fcntl(fd, F_SETFD, FD_CLOEXEC) < 0 || fcntl(fd, F_SETFL, O_NONBLOCK) < 0) {
        nb_pty_stop(id);
        return -1;
    }
    return id;
}

void nb_pty_resize(int id, int cols, int rows) {
    struct shell *s = job(id);
    struct winsize size = {.ws_row = rows, .ws_col = cols};
    if (s) ioctl(s->fd, TIOCSWINSZ, &size);
}

// Always drain the last output before reporting exit. A negative result
// encodes -(exit status + 1), leaving zero to mean nothing is ready yet.
int nb_pty_read(int id, unsigned char *buf, size_t cap) {
    struct shell *s = job(id);
    if (!s) return -1;
    ssize_t n = read(s->fd, buf, cap);
    if (n > 0) { s->eof = 0; return (int)n; }
    if (n < 0 && (errno == EAGAIN || errno == EINTR)) return 0;
    // A child can close its terminal before exiting. Avoid polling a
    // permanent hangup at full speed while waiting for the exit status.
    s->eof = 1;
    return reap(s, WNOHANG);
}

int nb_pty_write(int id, const unsigned char *buf, size_t len) {
    struct shell *s = job(id);
    if (!s) return -1;
    ssize_t n = write(s->fd, buf, len);
    s->writing = n < (ssize_t)len;
    if (n < 0 && (errno == EAGAIN || errno == EINTR)) return 0;
    return (int)n;
}

// Wake on keyboard input (1) or PTY activity (2). The event loop owns
// all reads and services every session once per turn, including hidden ones.
int nb_pty_wait(int ms) {
    struct pollfd fds[PTYS + 1] = {{.fd = STDIN_FILENO, .events = POLLIN}};
    nfds_t count = 1;
    for (int id = 1; id <= PTYS; ++id) {
        struct shell *s = job(id);
        if (!s || s->eof) continue;
        fds[count++] = (struct pollfd){.fd = s->fd, .events = POLLIN | (s->writing ? POLLOUT : 0)};
    }
    int rc = poll(fds, count, ms);
    if (rc <= 0) return rc < 0 ? -errno : 0;
    return fds[0].revents ? 1 : 2;
}
