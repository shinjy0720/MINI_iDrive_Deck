/* Minimal QNX 6.5 (ARM) libc declarations for building the ID6 HMI plugins with clang, without the QNX SDK.
 * Values checked against the shipped v0.7.20 plugins (WNOHANG 0x40, F_SETFL 4, O_NONBLOCK 0x80, CLOCK_MONOTONIC 2,
 * struct inheritance 0x58 bytes with sigmask at +8 / sigdefault at +16, SPAWN_SETSIGMASK|SPAWN_SETSIGDEF = 6, ECHILD 10, SIGTERM 15). */
#ifndef QNX_LIBC_H
#define QNX_LIBC_H
#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef int pid_t; typedef int ssize_t; typedef long off_t; typedef unsigned int socklen_t; typedef unsigned int mode_t;
typedef long time_t; typedef int clockid_t; typedef unsigned char sa_family_t; typedef uint16_t in_port_t; typedef uint32_t in_addr_t;
/* errno */
extern int *__get_errno_ptr(void);
#define errno (*__get_errno_ptr())
#define EPERM 1
#define ENOENT 2
#define ESRCH 3
#define EINTR 4
#define EIO 5
#define EBADF 9
#define ECHILD 10
#define EAGAIN 11
#define ENOMEM 12
#define EACCES 13
#define EBUSY 16
#define EEXIST 17
#define EINVAL 22
#define ENOSPC 28
#define ERANGE 34
#define EWOULDBLOCK EAGAIN
#define EINPROGRESS 236
#define EADDRINUSE 248
#define ETIMEDOUT 260
#define ECONNREFUSED 261
/* stdio */
typedef struct _Filedesc FILE;
#define EOF (-1)
#define SEEK_SET 0
#define SEEK_CUR 1
#define SEEK_END 2
FILE *fopen(const char *, const char *); int fclose(FILE *); size_t fread(void *, size_t, size_t, FILE *);
size_t fwrite(const void *, size_t, size_t, FILE *); char *fgets(char *, int, FILE *); int fgetc(FILE *); int feof(FILE *);
int ferror(FILE *); int fflush(FILE *); int fscanf(FILE *, const char *, ...); int sscanf(const char *, const char *, ...);
int snprintf(char *, size_t, const char *, ...); int vsnprintf(char *, size_t, const char *, va_list); int rename(const char *, const char *);
int fprintf(FILE *, const char *, ...); int fputs(const char *, FILE *);
/* stdlib */
double strtod(const char *, char **); long strtol(const char *, char **, int); unsigned long strtoul(const char *, char **, int);
unsigned long long strtoull(const char *, char **, int); long long strtoll(const char *, char **, int); int atoi(const char *);
void *malloc(size_t); void free(void *); void *calloc(size_t, size_t); void *realloc(void *, size_t); int mkstemp(char *);
char *getenv(const char *); void abort(void); void exit(int);
static inline int abs(int x) { return x < 0 ? -x : x; }
/* string */
void *memcpy(void *, const void *, size_t); void *memmove(void *, const void *, size_t); void *memset(void *, int, size_t);
int memcmp(const void *, const void *, size_t); void *memchr(const void *, int, size_t); size_t strlen(const char *);
int strcmp(const char *, const char *); int strncmp(const char *, const char *, size_t); char *strcpy(char *, const char *);
char *strncpy(char *, const char *, size_t); char *strcat(char *, const char *); char *strchr(const char *, int);
char *strrchr(const char *, int); char *strstr(const char *, const char *); size_t strspn(const char *, const char *);
size_t strcspn(const char *, const char *); char *strerror(int); int strcasecmp(const char *, const char *);
int strncasecmp(const char *, const char *, size_t);
/* unistd / fcntl */
#define F_OK 0
#define O_RDONLY 0
#define O_WRONLY 1
#define O_RDWR 2
#define O_APPEND 0x08
#define O_NONBLOCK 0x80
#define O_CREAT 0x100
#define O_TRUNC 0x200
#define O_EXCL 0x400
#define F_DUPFD 0
#define F_GETFD 1
#define F_SETFD 2
#define F_GETFL 3
#define F_SETFL 4
#define FD_CLOEXEC 1
int open(const char *, int, ...); int fcntl(int, int, ...); int close(int); ssize_t read(int, void *, size_t);
ssize_t write(int, const void *, size_t); int unlink(const char *); int fsync(int); int pipe(int[2]); int access(const char *, int);
int usleep(unsigned); unsigned sleep(unsigned); pid_t getpid(void); int dup2(int, int); off_t lseek(int, off_t, int);
/* signal / wait / spawn */
typedef struct { long __bits[2]; } sigset_t;
typedef int sig_atomic_t;
#define SIGHUP 1
#define SIGINT 2
#define SIGQUIT 3
#define SIGKILL 9
#define SIGPIPE 13
#define SIGALRM 14
#define SIGTERM 15
#define SIGUSR1 16
#define SIGUSR2 17
#define SIGCHLD 18
void (*signal(int, void (*)(int)))(int); pid_t getppid(void); unsigned alarm(unsigned);   /* 12/24: mini-most-collector */
int sigemptyset(sigset_t *); int sigfillset(sigset_t *); int sigaddset(sigset_t *, int); int kill(pid_t, int);
#define WNOHANG 0x40
pid_t waitpid(pid_t, int *, int);
#define WIFEXITED(s) (((s) & 0xff) == 0)
#define WEXITSTATUS(s) (((s) >> 8) & 0xff)
#define WIFSIGNALED(s) (((s) & 0xff) != 0 && ((s) & 0xff) != 0x7f)
#define WTERMSIG(s) ((s) & 0x7f)
struct inheritance { unsigned long flags; pid_t pgroup; sigset_t sigmask; sigset_t sigdefault; unsigned char __rest[0x58 - 24]; };
#define SPAWN_SETGROUP 0x0001
#define SPAWN_SETSIGMASK 0x0002
#define SPAWN_SETSIGDEF 0x0004
pid_t spawn(const char *, int, const int[], const struct inheritance *, char *const[], char *const[]);
/* time */
struct timespec { time_t tv_sec; long tv_nsec; };
#define CLOCK_REALTIME 0
#define CLOCK_MONOTONIC 2
int clock_gettime(clockid_t, struct timespec *); time_t time(time_t *); int nanosleep(const struct timespec *, struct timespec *);
/* sockets */
struct sockaddr { uint8_t sa_len; sa_family_t sa_family; char sa_data[14]; };
struct in_addr { in_addr_t s_addr; };
struct sockaddr_in { uint8_t sin_len; sa_family_t sin_family; in_port_t sin_port; struct in_addr sin_addr; char sin_zero[8]; };
#define AF_INET 2
#define PF_INET AF_INET
#define SOCK_STREAM 1
#define SOCK_DGRAM 2
#define IPPROTO_TCP 6
#define IPPROTO_UDP 17
#define INADDR_ANY ((in_addr_t)0)
#define INADDR_LOOPBACK ((in_addr_t)0x7f000001)
#define SOL_SOCKET 0xffff
#define SO_REUSEADDR 0x0004
#define MSG_DONTWAIT 0x80
int socket(int, int, int); int bind(int, const struct sockaddr *, socklen_t); int connect(int, const struct sockaddr *, socklen_t);
ssize_t recv(int, void *, size_t, int); ssize_t send(int, const void *, size_t, int);
ssize_t sendto(int, const void *, size_t, int, const struct sockaddr *, socklen_t);
ssize_t recvfrom(int, void *, size_t, int, struct sockaddr *, socklen_t *); int setsockopt(int, int, int, const void *, socklen_t);
int inet_pton(int, const char *, void *);
static inline uint16_t htons(uint16_t v) { return (uint16_t)((v << 8) | (v >> 8)); }
static inline uint16_t ntohs(uint16_t v) { return htons(v); }
static inline uint32_t htonl(uint32_t v) { return __builtin_bswap32(v); }
static inline uint32_t ntohl(uint32_t v) { return __builtin_bswap32(v); }
/* ctype (QNX's macros use a _Ctype table; plain functions here) */
static inline int isdigit(int c) { return c >= '0' && c <= '9'; }
static inline int isspace(int c) { return c == ' ' || (c >= 9 && c <= 13); }
static inline int isalpha(int c) { return (c | 32) >= 'a' && (c | 32) <= 'z'; }
static inline int isalnum(int c) { return isdigit(c) || isalpha(c); }
static inline int isxdigit(int c) { return isdigit(c) || ((c | 32) >= 'a' && (c | 32) <= 'f'); }
static inline int isupper(int c) { return c >= 'A' && c <= 'Z'; }
static inline int islower(int c) { return c >= 'a' && c <= 'z'; }
static inline int isprint(int c) { return c >= 32 && c < 127; }
static inline int toupper(int c) { return islower(c) ? c - 32 : c; }
static inline int tolower(int c) { return isupper(c) ? c + 32 : c; }
/* locale */
struct lconv { char *decimal_point; char *thousands_sep; char *grouping; };
struct lconv *localeconv(void);
/* math (libm.so.2) */
double fabs(double); double floor(double); double ceil(double); double sqrt(double); double pow(double, double);
double fmod(double, double); double log10(double); double exp(double); double log(double); double round(double);
long lround(double); double modf(double, double *); double sin(double); double cos(double); double atan2(double, double);
#define HUGE_VAL __builtin_huge_val()
#define INFINITY __builtin_inff()
#define NAN __builtin_nanf("")
#define isnan(x) __builtin_isnan(x)
#define isinf(x) __builtin_isinf(x)
#define isfinite(x) __builtin_isfinite(x)
#define signbit(x) __builtin_signbit(x)
/* dlfcn (QNX: RTLD_LAZY 1, RTLD_NOW 2) */
#define RTLD_LAZY 0x0001
#define RTLD_NOW 0x0002
#define RTLD_GLOBAL 0x0200   /* ID6 Apps collector: dlopen(.., 0x202) */
void *dlopen(const char *, int); void *dlsym(void *, const char *); char *dlerror(void);   /* 12/22: why the DSI library did not load */
#ifdef __cplusplus
}
#endif
#endif
