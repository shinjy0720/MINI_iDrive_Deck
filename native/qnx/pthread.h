/* QNX 6.5 (ARM) pthreads, only what the MOST tunnel code (src/most, from ID6 Apps, MIT) uses. Checked against the shipped ID6 Apps
 * collector (boostdeck-collector-qnx): the static mutex initializer is { 0x80000000, 0xffffffff } (three of them in its .data),
 * pthread_sigmask(0 = SIG_BLOCK, ...), pthread_condattr_setclock(&a, 2 = CLOCK_MONOTONIC). The attribute types are over-sized on
 * purpose (QNX's are 32 bytes): the library only writes its own bytes. */
#ifndef QNX_PTHREAD_H
#define QNX_PTHREAD_H
#include "qnx_libc.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef int pthread_t;
typedef struct { int __count; unsigned __owner; } pthread_mutex_t;   /* QNX sync_t */
typedef struct { int __count; unsigned __owner; } pthread_cond_t;
typedef struct { int __w[16]; } pthread_mutexattr_t;
typedef struct { int __w[16]; } pthread_condattr_t;
typedef struct { int __w[32]; } pthread_attr_t;
#define PTHREAD_MUTEX_INITIALIZER { (int)0x80000000, 0xffffffffu }
int pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
int pthread_join(pthread_t, void **);
int pthread_detach(pthread_t);   /* 12/22: MINIAmbient's BDC check thread */
int pthread_mutex_init(pthread_mutex_t *, const pthread_mutexattr_t *);
int pthread_mutex_lock(pthread_mutex_t *);
int pthread_mutex_unlock(pthread_mutex_t *);
int pthread_cond_init(pthread_cond_t *, const pthread_condattr_t *);
int pthread_cond_broadcast(pthread_cond_t *);
int pthread_cond_timedwait(pthread_cond_t *, pthread_mutex_t *, const struct timespec *);
int pthread_condattr_init(pthread_condattr_t *);
int pthread_condattr_destroy(pthread_condattr_t *);
int pthread_condattr_setclock(pthread_condattr_t *, clockid_t);
#define SIG_BLOCK 0
#define SIG_UNBLOCK 1
#define SIG_SETMASK 2
int pthread_sigmask(int, const sigset_t *, sigset_t *);
#ifdef __cplusplus
}
#endif
#endif
