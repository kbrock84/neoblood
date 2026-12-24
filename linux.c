#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/openat2.h>
#include <sys/syscall.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <unistd.h>

static int path_of(char out[PATH_MAX], const char *p, size_t n) {
    if (!n || n >= PATH_MAX || memchr(p, 0, n)) return 0;
    memcpy(out, p, n);
    out[n] = 0;
    return 1;
}

// Pin the directory while Blood checks and publishes the file. A changed
// parent must never redirect a save, even if both files have identical bytes.
int nb_directory(const char *p, size_t n) {
    char path[PATH_MAX];
    if (!path_of(path,p,n)) return -1;
    struct open_how how = {
        .flags = O_PATH | O_DIRECTORY | O_CLOEXEC,
        .resolve = RESOLVE_NO_SYMLINKS
    };
    return syscall(SYS_openat2, AT_FDCWD, path, &how, sizeof how);
}

// Renaming an atomic replacement would sever hard links and lose xattrs.
// Refuse kinds of metadata that save_atomic cannot reproduce.
int nb_replaceable(const char *p, size_t n) {
    char path[PATH_MAX];
    struct stat st, dir;
    if (!path_of(path,p,n) || lstat(path,&st) || !S_ISREG(st.st_mode) ||
        st.st_nlink != 1 || st.st_uid != geteuid() || (st.st_mode & 07000) ||
        llistxattr(path,NULL,0) != 0) return 0;
    char *slash = strrchr(path,'/');
    if (slash) slash[slash == path] = 0;
    if (stat(slash ? path : ".", &dir)) return 0;
    return st.st_gid == ((dir.st_mode & S_ISGID) ? dir.st_gid : getegid());
}

// Reserve a private recovery slot per absolute path. The lock survives
// atomic replacements of the snapshot, and is released on process death.
int nb_reserve(const char *p, size_t n, unsigned char *out, size_t cap) {
    char path[PATH_MAX], dir[PATH_MAX], root[PATH_MAX], key[PATH_MAX];
    const char *home = getenv("HOME");
    if (!home || *home != '/' || !path_of(path,p,n)) return -1;
    char *slash = strrchr(path,'/');
    const char *leaf = slash ? slash+1 : path;
    if (slash) *slash = 0;
    if (!realpath(!slash ? "." : slash == path ? "/" : path, dir)) return -1;
    if ((size_t)snprintf(key,sizeof key,"%s/%s",dir,leaf) >= sizeof key) return -1;
    if ((size_t)snprintf(root,sizeof root,"%s/.neoblood-recovery",home) >= sizeof root) return -1;
    if (mkdir(root,0700) && errno != EEXIST) return -1;
    struct stat st;
    if (lstat(root,&st) || !S_ISDIR(st.st_mode) || st.st_uid != geteuid() || (st.st_mode & 077)) return -1;
    uint64_t hash = 14695981039346656037ULL;
    for (const unsigned char *b=(unsigned char*)key; *b; ++b) hash = (hash ^ *b)*1099511628211ULL;
    char lock[PATH_MAX];
    if ((size_t)snprintf(lock,sizeof lock,"%s/%016llx.lock",root,(unsigned long long)hash) >= sizeof lock) return -1;
    int fd = open(lock,O_RDWR|O_CLOEXEC|O_NOFOLLOW|O_CREAT|O_NONBLOCK,0600);
    if (fd < 0) return -1;
    char prior[PATH_MAX];
    size_t len = strlen(key);
    if (flock(fd,LOCK_EX|LOCK_NB) || fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_nlink != 1 ||
        (st.st_size ? ((size_t)st.st_size != len || read(fd,prior,len) != (ssize_t)len || memcmp(key,prior,len))
                    : write(fd,key,len) != (ssize_t)len) ||
        (size_t)snprintf((char*)out,cap,"%s/%016llx.buf",root,(unsigned long long)hash) >= cap) {
        close(fd);
        return -1;
    }
    return fd;
}

void nb_release(int fd) { if (fd >= 0) close(fd); }

#include <linux/fs.h>

// Check every intermediate component, including the displayed directory.
// A symlink in the source tree must not redirect a typed target.
static int plain_parents(char *path) {
    struct stat st;
    for (char *c = path; *c; ++c) {
        if (*c != '/') continue;
        *c = 0;
        int ok = !lstat(path,&st) && S_ISDIR(st.st_mode);
        *c = '/';
        if (!ok) return 0;
    }
    return 1;
}

// All viewer operations are single-file and refuse to follow leaf symlinks.
// Publish with NOREPLACE. A failed copy never leaves a partial destination.
int nb_file(int op, const char *a, size_t na, const char *b, size_t nb) {
    char src[PATH_MAX], dst[PATH_MAX], temp[PATH_MAX];
    struct stat st;
    if (!path_of(dst,b,nb) || !plain_parents(dst)) return -1;
    if (op == 0) {
        int f = open(dst,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
        return f < 0 ? -1 : close(f);
    }
    if (!path_of(src,a,na) || !plain_parents(src) || lstat(src,&st) || !S_ISREG(st.st_mode)) return -1;
    if (op == 1) return renameat2(AT_FDCWD,src,AT_FDCWD,dst,RENAME_NOREPLACE);
    if (st.st_size > 8388608 || (size_t)snprintf(temp,sizeof temp,"%s.nb-XXXXXX",dst) >= sizeof temp) return -1;
    int f = open(src,O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
    if (f < 0) return -1;
    int t = mkstemp(temp);
    if (t < 0) { close(f); return -1; }
    char buf[32768];
    ssize_t got, total = 0;
    while ((got = read(f,buf,sizeof buf)) > 0) {
        total += got;
        if (total > st.st_size || write(t,buf,got) != got) break;
    }
    int ok = got == 0 && total == st.st_size && fsync(t)==0;
    if (close(t)) ok = 0;
    close(f);
    if (ok && renameat2(AT_FDCWD,temp,AT_FDCWD,dst,RENAME_NOREPLACE)==0) return 0;
    unlink(temp);
    return -1;
}

int nb_peek(const char *p, size_t n, unsigned char *buf, size_t cap) {
    char path[PATH_MAX];
    if (!path_of(path,p,n)) return -1;
    int f = open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
    if (f < 0) return -1;
    struct stat st;
    int result = fstat(f,&st) || !S_ISREG(st.st_mode) ? -1 : (int)read(f,buf,cap);
    close(f);
    return result;
}
