/* SPDX-License-Identifier: GPL-2.0-or-later
 * QEMU-only launcher compatibility adapter for the pinned PR1.3
 * applauncherd/M booster: the Aegis credential grant and the MeeGoTouch
 * local-theme shim for the prewarmed-MApplication reuse path.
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
 *
 * The forked boosted app inherits LD_PRELOAD, so this adapter stays mapped
 * there. Once the confinement for a reviewed app has been approved, every
 * later creds_* call in that process is forwarded to the real library; the
 * adapter only decides the two launcher credential requests in applauncherd.
 *
 * The MTheme constructor shim at the end of this file is the second, equally
 * narrow adaptation: it forces the local theme service when the original
 * launcher reuses the prewarmed MApplication (see its comment). It only acts
 * inside processes that inherit this preload from applauncherd.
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
extern long read(int, void *, unsigned long);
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
static int in_app;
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


/* Minimal MD5 for the invoker audit identity. The bytes are compared with the
 * pinned /usr/bin/invoker digest by the host validator after the invoker
 * process (which can exit after a single-instance activation) is gone. */
static unsigned int rol32(unsigned int x, unsigned int c)
{
    return (x << c) | (x >> (32 - c));
}

static const unsigned int md5_k[64] = {
    0xd76aa478u, 0xe8c7b756u, 0x242070dbu, 0xc1bdceeeu, 0xf57c0fafu, 0x4787c62au, 0xa8304613u, 0xfd469501u,
    0x698098d8u, 0x8b44f7afu, 0xffff5bb1u, 0x895cd7beu, 0x6b901122u, 0xfd987193u, 0xa679438eu, 0x49b40821u,
    0xf61e2562u, 0xc040b340u, 0x265e5a51u, 0xe9b6c7aau, 0xd62f105du, 0x02441453u, 0xd8a1e681u, 0xe7d3fbc8u,
    0x21e1cde6u, 0xc33707d6u, 0xf4d50d87u, 0x455a14edu, 0xa9e3e905u, 0xfcefa3f8u, 0x676f02d9u, 0x8d2a4c8au,
    0xfffa3942u, 0x8771f681u, 0x6d9d6122u, 0xfde5380cu, 0xa4beea44u, 0x4bdecfa9u, 0xf6bb4b60u, 0xbebfbc70u,
    0x289b7ec6u, 0xeaa127fau, 0xd4ef3085u, 0x04881d05u, 0xd9d4d039u, 0xe6db99e5u, 0x1fa27cf8u, 0xc4ac5665u,
    0xf4292244u, 0x432aff97u, 0xab9423a7u, 0xfc93a039u, 0x655b59c3u, 0x8f0ccc92u, 0xffeff47du, 0x85845dd1u,
    0x6fa87e4fu, 0xfe2ce6e0u, 0xa3014314u, 0x4e0811a1u, 0xf7537e82u, 0xbd3af235u, 0x2ad7d2bbu, 0xeb86d391u
};

static const unsigned char md5_s[64] = {
    7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
    5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
    4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
    6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21
};

static void md5_block(unsigned int st[4], const unsigned char block[64])
{
    unsigned int m[16];
    for (unsigned i = 0; i < 16; i++) {
        m[i] = (unsigned)block[4 * i] | ((unsigned)block[4 * i + 1] << 8) |
               ((unsigned)block[4 * i + 2] << 16) | ((unsigned)block[4 * i + 3] << 24);
    }
    unsigned int a = st[0], b = st[1], c = st[2], d = st[3];
    for (unsigned i = 0; i < 64; i++) {
        unsigned int f, g;
        if (i < 16) { f = (b & c) | (~b & d); g = i; }
        else if (i < 32) { f = (d & b) | (~d & c); g = (5 * i + 1) % 16; }
        else if (i < 48) { f = b ^ c ^ d; g = (3 * i + 5) % 16; }
        else { f = c ^ (b | ~d); g = (7 * i) % 16; }
        unsigned int temp = d;
        d = c; c = b;
        b = b + rol32(a + f + md5_k[i] + m[g], md5_s[i]);
        a = temp;
    }
    st[0] += a; st[1] += b; st[2] += c; st[3] += d;
}

static int md5_file(const char *path, unsigned char out[16])
{
    int fd = open(path, 0);
    if (fd < 0) return 0;
    unsigned int st[4] = {0x67452301u, 0xefcdab89u, 0x98badcfeu, 0x10325476u};
    unsigned char buf[64];
    unsigned long long total = 0;
    int ok = 1;
    for (;;) {
        unsigned long n = 0;
        while (n < 64) {
            long r = read(fd, buf + n, 64 - n);
            if (r < 0) { ok = 0; break; }
            if (r == 0) break;
            n += (unsigned long)r;
        }
        if (!ok) break;
        if (n == 64) { md5_block(st, buf); total += 64; continue; }
        unsigned long long bits = (total + n) * 8;
        buf[n] = 0x80;
        for (unsigned i = n + 1; i < 64; i++) buf[i] = 0;
        if (n + 1 > 56) {
            md5_block(st, buf);
            for (unsigned i = 0; i < 64; i++) buf[i] = 0;
        }
        for (unsigned i = 0; i < 8; i++) buf[56 + i] = (unsigned char)(bits >> (8 * i));
        md5_block(st, buf);
        break;
    }
    close(fd);
    if (!ok) return 0;
    for (unsigned i = 0; i < 4; i++) {
        out[4 * i] = (unsigned char)(st[i]);
        out[4 * i + 1] = (unsigned char)(st[i] >> 8);
        out[4 * i + 2] = (unsigned char)(st[i] >> 16);
        out[4 * i + 3] = (unsigned char)(st[i] >> 24);
    }
    return 1;
}

static void audit_invoker_md5(int value, const unsigned char digest[16])
{
    char line[160];
    unsigned used = 0;
    const char *text = "N00_LAUNCHER_COMPAT event=invoker value=";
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
    text = " exe_md5=";
    while (*text && used + 1 < sizeof line) line[used++] = *text++;
    static const char hex[] = "0123456789abcdef";
    for (unsigned i = 0; i < 16 && used + 3 < sizeof line; i++) {
        line[used++] = hex[digest[i] >> 4];
        line[used++] = hex[digest[i] & 15];
    }
    if (used + 1 < sizeof line) line[used++] = '\n';
    if (log_fd < 0) {
        log_fd = open("/tmp/n00-launcher-compat.log",
                      O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC | O_NOFOLLOW, 0600);
    }
    if (log_fd >= 0) (void)write(log_fd, line, used);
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
    /* After the application has been confined, the process is the app (not
     * applauncherd): forward every libcreds call to the real library so its
     * own peer checks and other credential use behave as on a stock system. */
    if (in_app) return real(name, value);
    if (text_equal(name, "applauncherd-launcher::access")) {
        /* The launch label is replaced by the real session user only. */
        return real("UID::user", value);
    }
    return real(name, value);
}

creds_t creds_getpeer(int fd)
{
    if (in_app) {
        typedef creds_t (*GetPeer)(int);
        GetPeer real = (GetPeer)next_symbol("creds_getpeer");
        return real ? real(fd) : 0;
    }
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
    {
        /* Record the invoker executable digest at grant time: the invoker
         * that activates an existing single instance exits before the host
         * can inspect its /proc entry again. */
        char path[40];
        unsigned used = 0;
        const char *head = "/proc/";
        while (*head) path[used++] = *head++;
        int pid = peer;
        char digits[12];
        unsigned count = 0;
        do { digits[count++] = (char)('0' + pid % 10); pid /= 10; } while (pid);
        while (count) path[used++] = digits[--count];
        const char *tail = "/exe";
        while (*tail) path[used++] = *tail++;
        path[used] = 0;
        unsigned char digest[16];
        if (md5_file(path, digest)) audit_invoker_md5(peer, digest);
        else audit("invoker", 0, peer);
    }
    return session;
}

long creds_confine2(const char *path, int flags, const creds_t grant)
{
    if (in_app) {
        typedef long (*Confine2)(const char *, int, const creds_t);
        Confine2 real = (Confine2)next_symbol("creds_confine2");
        return real ? real(path, flags, grant) : -1;
    }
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
            in_app = 1;
            audit("app", allowed_names[i], getpid());
            return 0;
        }
    }
    audit("reject-confine", path, 0);
    return -1;
}

/*
 * MeeGoTouch local-theme shim for the prewarmed-MApplication reuse path.
 *
 * MComponentCache keeps the prewarmed MApplication when the real application
 * arguments carry no "extra" option (in particular no -graphicssystem).  The
 * cached instance was created by the M booster with MTheme::RemoteTheme (the
 * ARM default).  On the PR1.3 device mthemedaemon supplies the theme, but in
 * this QEMU raster/local-theme environment remote pixmap delivery is not
 * available and every pixmap is drawn as the red invalid-pixmap fill.
 * MComponentData::reinit() parses -local-theme on the reuse path but does not
 * apply the parsed theme service to the existing MTheme.  Force the local
 * theme at MTheme construction instead, so the prewarmed theme behaves like
 * the -local-theme instance the direct invoker creates.  Only the original
 * launcher path preloads this adapter; the direct path passes -local-theme
 * on the command line as before.
 */
static void theme_force_local(void *self, const void *name, const void *imglist,
                              int service, const char *symbol)
{
    typedef void (*Ctor)(void *, const void *, const void *, int);
    Ctor real = (Ctor)next_symbol(symbol);
    if (!real) return;
    /* MTheme::ThemeService: AnyTheme = 0, RemoteTheme = 1, LocalTheme = 2. */
    if (service == 1) service = 2;
    real(self, name, imglist, service);
}

void n00_mtheme_c1(void *self, const void *name, const void *imglist, int service)
    __asm__("_ZN6MThemeC1ERK7QStringS2_NS_12ThemeServiceE");
void n00_mtheme_c1(void *self, const void *name, const void *imglist, int service)
{
    theme_force_local(self, name, imglist, service,
                      "_ZN6MThemeC1ERK7QStringS2_NS_12ThemeServiceE");
}

void n00_mtheme_c2(void *self, const void *name, const void *imglist, int service)
    __asm__("_ZN6MThemeC2ERK7QStringS2_NS_12ThemeServiceE");
void n00_mtheme_c2(void *self, const void *name, const void *imglist, int service)
{
    theme_force_local(self, name, imglist, service,
                      "_ZN6MThemeC2ERK7QStringS2_NS_12ThemeServiceE");
}
