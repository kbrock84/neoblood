#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#ifdef __APPLE__
#include <sys/acl.h>
#include <sys/clonefile.h>
#else
#include <linux/openat2.h>
#include <sys/syscall.h>
#include <linux/fs.h>
#endif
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
#ifdef __APPLE__
    // The single-threaded file operations below run to completion before
    // dispatching another key or spawning an adapter. The returned descriptor
    // restores the caller's directory even if a parent is renamed.
    // Darwin exposes these system directories as links to /private.
    // Spell out just those roots, then still reject every user symlink.
    char physical[PATH_MAX];
    const char *name = path;
    if (!strcmp(path,"/tmp") || !strncmp(path,"/tmp/",5) ||
        !strcmp(path,"/var") || !strncmp(path,"/var/",5) ||
        !strcmp(path,"/etc") || !strncmp(path,"/etc/",5)) {
        if ((size_t)snprintf(physical,sizeof physical,"/private%s",path) >= sizeof physical) return -1;
        name = physical;
    }
    int parent = open(name,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW_ANY);
    if (parent < 0) return -1;
    int prior = open(".",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    if (prior >= 0 && fchdir(parent)) { close(prior); prior = -1; }
    close(parent);
    return prior;
#else
    struct open_how how = {
        .flags = O_PATH | O_DIRECTORY | O_CLOEXEC,
        .resolve = RESOLVE_NO_SYMLINKS
    };
    return syscall(SYS_openat2, AT_FDCWD, path, &how, sizeof how);
#endif
}

void nb_unpin(int fd) {
    if (fd < 0) return;
#ifdef __APPLE__
    // Never continue editing in the wrong directory.
    if (fchdir(fd)) abort();
#endif
    close(fd);
}

// The normal atomic writer preserves mode, but cannot transfer extended
// attributes. Only publish a staged sibling that can keep the metadata.
enum { NB_PLAIN = -1, NB_UNSAFE = -2, NB_ATTRS = -3, NB_ACL = -4, NB_FLAGS = -5 };

#ifdef __APPLE__
static int plain_acl(int fd) {
    acl_t acl = acl_get_fd_np(fd, ACL_TYPE_EXTENDED);
    if (!acl) return errno == ENOENT;
    acl_entry_t entry;
    int empty = acl_get_entry(acl, ACL_FIRST_ENTRY, &entry) != 0;
    acl_free(acl);
    return empty;
}

// A native clone carries macOS-managed provenance and Finder metadata.
// Never remove, synthesize or set a provenance attribute ourselves.
static int stage_attrs(int src, const char *tmp) {
    ssize_t size = flistxattr(src, NULL, 0, 0);
    if (size == 0) return NB_PLAIN;
    if (size < 0 || fclonefileat(src, AT_FDCWD, tmp, 0)) return NB_ATTRS;
    int fd = open(tmp, O_WRONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
    if (fd < 0) unlink(tmp);
    return fd < 0 ? NB_ATTRS : fd;
}
#else
// Linux has no clonefile equivalent for metadata. Copy only ordinary user
// attributes. Never transfer capabilities, security labels or ACLs as data.
static int stage_attrs(int src, const char *tmp) {
    ssize_t size = flistxattr(src, NULL, 0);
    if (size == 0) return NB_PLAIN;
    if (size < 0 || size > XATTR_LIST_MAX) return NB_ATTRS;
    char *names = malloc(size);
    if (!names || flistxattr(src, names, size) != size) { free(names); return NB_ATTRS; }
    int fd = open(tmp, O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC, 0600);
    if (fd < 0) { free(names); return NB_ATTRS; }
    for (char *key = names; key < names + size; key += strlen(key) + 1) {
        unsigned char value[XATTR_SIZE_MAX];
        ssize_t n = fgetxattr(src, key, value, sizeof value);
        if (strncmp(key, "user.", 5) || n < 0 || fsetxattr(fd, key, value, n, 0)) {
            close(fd);
            unlink(tmp);
            fd = NB_ATTRS;
            break;
        }
    }
    free(names);
    return fd;
}
#endif

// Return a descriptor owned by Blood, NB_PLAIN for the normal fast path,
// or a refusal. Both names are in the already pinned directory.
int nb_stage_save(const char *p, size_t n, const char *q, size_t m) {
    char path[PATH_MAX], tmp[PATH_MAX];
    struct stat st, dir, staged;
    if (!path_of(path,p,n) || !path_of(tmp,q,m)) return NB_UNSAFE;
    int src = open(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if (src < 0) return NB_UNSAFE;
    int rc = NB_UNSAFE;
    if (fstat(src,&st) || !S_ISREG(st.st_mode) || st.st_nlink != 1 ||
        st.st_uid != geteuid() || (st.st_mode & 07000)) goto done;
    char *slash = strrchr(path,'/');
    if (slash) slash[slash == path] = 0;
    if (stat(slash ? path : ".", &dir)) goto done;
#ifdef __APPLE__
    if (st.st_flags) { rc = NB_FLAGS; goto done; }
    if (!plain_acl(src)) { rc = NB_ACL; goto done; }
    if (st.st_gid != dir.st_gid) goto done;
#else
    if (st.st_gid != ((dir.st_mode & S_ISGID) ? dir.st_gid : getegid())) goto done;
#endif
    rc = stage_attrs(src, tmp);
    if (rc >= 0 && (fstat(rc,&staged) || !S_ISREG(staged.st_mode) ||
        staged.st_nlink != 1 || staged.st_ino == st.st_ino ||
        staged.st_uid != st.st_uid || staged.st_gid != st.st_gid ||
#ifdef __APPLE__
        !plain_acl(rc) ||
#endif
        fchmod(rc, 0600) || ftruncate(rc, 0))) {
        close(rc);
        unlink(tmp);
        rc = NB_ATTRS;
    }
done:
    close(src);
    return rc;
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

static int move_exclusive(const char *src,const char *dst) {
#ifdef __APPLE__
    return renamex_np(src,dst,RENAME_EXCL);
#else
    return renameat2(AT_FDCWD,src,AT_FDCWD,dst,RENAME_NOREPLACE);
#endif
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
    if (op == 1) return move_exclusive(src,dst);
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
    if (ok && move_exclusive(temp,dst)==0) return 0;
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
