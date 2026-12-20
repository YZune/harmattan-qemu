/* SPDX-License-Identifier: GPL-2.0-or-later
 * QEMU-only credential adapter for the pinned PR1.3 applauncherd/M booster.
 *
 * The default SDK kernel and rescue userspace do not have the original
 * Aegis launch credential. The stock invoker/applauncherd exchange still
 * runs unchanged; this preloaded adapter only binds the daemon's peer
 * credential grant to a verified invoker process and allows the two
 * reviewed application executables. It never changes a Linux UID, GID or
 * capability, and it is not a replacement for the product security domain.
 * The allowed paths are intentionally the only applications exercised by
 * this stage; extend the table only with matching host validation and
 * root-owned/read-only executable checks.
 */
typedef int creds_type_t;
typedef long creds_value_t;
typedef struct _creds_struct *creds_t;

extern void *dlsym(void *, const char *);
extern int getsockopt(int, int, int, void *, unsigned int *);
extern int getpid(void);
extern unsigned getuid(void);
extern unsigned geteuid(void);
extern unsigned getgid(void);
extern unsigned getegid(void);
extern int readlink(const char *, char *, unsigned long);
extern int access(const char *, int);
extern int open(const char *, int, ...);
extern int write(int, const void *, unsigned long);
extern int close(int);
extern int getgroups(int, void *);
extern int strcmp(const char *, const char *);
extern int strncmp(const char *, const char *, unsigned long);
extern unsigned long strlen(const char *);

#define CREDS_BAD (-1)
#define SO_PEERCRED 17
#define SOL_SOCKET 1
#define W_OK 2
#define O_WRONLY 1
#define O_CREAT 0100
#define O_APPEND 02000
#define O_CLOEXEC 02000000
#define O_NOFOLLOW 0400000

struct ucred {
    int pid;
    unsigned uid;
    unsigned gid;
};

typedef long (*Str2Creds)(const char *, creds_value_t *);
typedef int (*CredsAdd)(creds_t *, creds_type_t, creds_value_t);
typedef void (*CredsFree)(creds_t);

static creds_t session;
static int recipient;
static int application;
static int log_fd = -1;

/* The two reviewed application entry points. Keep this table and the host
 * arm64-launcher validator in sync; an unknown path is denied. */
static const char *const allowed_paths[] = {"/usr/bin/calc", "/usr/bin/notes"};
static const char *const allowed_names[] = {"calc", "notes"};

static void *next_symbol(const char *name)
{
    return dlsym((void *)-1, name);
}

static int text_equal(const char *a, const char *b)
{
    if (!a || !b) return 0;
    return strcmp(a, b) == 0;
}

static int as_user(void)
{
    return getuid() > 1 && getuid() == geteuid() && getgid() == getegid() &&
           getgroups(0, 0) >= 0;
}

static void audit(const char *event, const char *name, int value)
{
    char line[128];
    unsigned used = 0;
    const char *text = "N00_LAUNCHER_COMPAT event=";
    while (*text && used + 1 < sizeof line) line[used++] = *text++;
    text = event;
    while (*text && used + 1 < sizeof line) line[used++] = *text++;
    if (name) {
        text = " name=";
        while (*text && used + 1 < sizeof line) line[used++] = *text++;
        text = name;
        while (*text && used + 1 < sizeof line) line[used++] = *text++;
    }
    text = " value=";
    while (*text && used + 1 < sizeof line) line[used++] = *text++;
    if (value < 0) {
        if (used + 1 < sizeof line) line[used++] = '-';
        value = -value;
    }
    char digits[12];
    unsigned count = 0;
    do {
        digits[count++] = (char)('0' + value % 10);
        value /= 10;
    } while (value);
    while (count && used + 1 < sizeof line) line[used++] = digits[--count];
    if (used + 1 < sizeof line) line[used++] = '\n';
    if (log_fd < 0) {
        log_fd = open("/tmp/n00-launcher-compat.log",
                      O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC | O_NOFOLLOW, 0600);
    }
    if (log_fd >= 0) {
        (void)write(log_fd, line, used);
    }
}

static int writable_by_user(const char *path)
{
    return access(path, W_OK) == 0 || access("/usr/bin", W_OK) == 0;
}

/* Bind the session grant to a real Unix peer whose executable is the
 * root-owned, non-user-writable original invoker. */
static int verified_invoker_peer(int fd)
{
    struct ucred peer;
    unsigned int length = sizeof peer;
    char path[40];
    char exe[64];
    int used = 0;
    int pid;
    if (!as_user()) return 0;
    if (getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &peer, &length) != 0 ||
        length != sizeof peer || peer.pid < 2 || peer.uid != getuid() ||
        peer.gid != getgid()) {
        audit("reject-peer", "credentials", (int)peer.pid);
        return 0;
    }
    /* "/proc/<pid>/exe" without stdio. */
    const char prefix[] = "/proc/";
    for (unsigned i = 0; prefix[i]; ++i) path[used++] = prefix[i];
    pid = peer.pid;
    char digits[12];
    unsigned count = 0;
    do {
        digits[count++] = (char)('0' + pid % 10);
        pid /= 10;
    } while (pid);
    while (count) path[used++] = digits[--count];
    const char suffix[] = "/exe";
    for (unsigned i = 0; suffix[i]; ++i) path[used++] = suffix[i];
    path[used] = 0;
    used = (int)readlink(path, exe, sizeof exe - 1);
    if (used <= 0) {
        audit("reject-peer", "exe-read", (int)peer.pid);
        return 0;
    }
    exe[used] = 0;
    if (!text_equal(exe, "/usr/bin/invoker") ||
        writable_by_user("/usr/bin/invoker")) {
        audit("reject-peer", "exe", (int)peer.pid);
        return 0;
    }
    return peer.pid;
}

long creds_str2creds(const char *name, creds_value_t *value)
{
    Str2Creds real = (Str2Creds)next_symbol("creds_str2creds");
    if (!real) return CREDS_BAD;
    if (text_equal(name, "applauncherd-launcher::access")) {
        /* The launch label is replaced by the real session user only. */
        return real("UID::user", value);
    }
    return real(name, value);
}

creds_t creds_getpeer(int fd)
{
    Str2Creds str2creds = (Str2Creds)next_symbol("creds_str2creds");
    CredsAdd add = (CredsAdd)next_symbol("creds_add");
    CredsFree free_creds = (CredsFree)next_symbol("creds_free");
    creds_value_t value = 0;
    int peer = verified_invoker_peer(fd);
    if (!str2creds || !add || !free_creds || !peer) return 0;
    if (session) {
        free_creds(session);
        session = 0;
    }
    long type = str2creds("UID::user", &value);
    if (type == CREDS_BAD || value != (long)getuid() ||
        add(&session, (creds_type_t)type, value) != 0 || !session) {
        session = 0;
        recipient = 0;
        audit("reject-grant", "uid", (int)getuid());
        return 0;
    }
    recipient = getpid();
    audit("invoker", 0, peer);
    return session;
}

long creds_confine2(const char *path, int flags, const creds_t grant)
{
    (void)flags;
    if (!path || !grant || grant != session || recipient != getpid() || !as_user()) {
        audit("reject-confine", path ? path : "none", 0);
        return -1;
    }
    for (unsigned i = 0; i < sizeof allowed_paths / sizeof *allowed_paths; ++i) {
        if (text_equal(path, allowed_paths[i]) && !writable_by_user(path)) {
            application = (int)i + 1;
            session = 0;
            recipient = 0;
            audit("app", allowed_names[i], getpid());
            return 0;
        }
    }
    audit("reject-confine", path, 0);
    return -1;
}
