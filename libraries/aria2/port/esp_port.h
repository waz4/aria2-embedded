// Force-included before every aria2 source: fills the gaps between what
// aria2 expects of a POSIX system and what ESP-IDF's newlib and lwIP have.
#pragma once

#include <sys/socket.h>

#ifdef __cplusplus
extern "C" {
#endif

const char *gai_strerror(int ecode);   // lwIP has no messages for EAI_*

// Not in ESP-IDF: no signals, no processes, no writev on VFS sockets.
typedef void (*a2_sighandler_t)(int);
a2_sighandler_t signal(int sig, a2_sighandler_t handler);
int execlp(const char *file, const char *arg, ...);
struct iovec;
ssize_t writev(int fd, const struct iovec *iov, int iovcnt);

// lwIP has no NI_* flags and ESP-IDF's getnameinfo() does not take aria2's;
// aria2 only ever asks for numeric hosts and ports, which a2_getnameinfo()
// does with inet_ntop().
#define NI_MAXHOST 1025
#define NI_MAXSERV 32
#define NI_NUMERICHOST 0x01
#define NI_NUMERICSERV 0x02
#define NI_NOFQDN 0x04
#define NI_NAMEREQD 0x08
#define NI_DGRAM 0x10
int a2_getnameinfo(const struct sockaddr *sa, socklen_t salen, char *host, socklen_t hostlen, char *serv,
                   socklen_t servlen, int flags);
#define getnameinfo a2_getnameinfo

// Why aria2 dropped a peer, a bad piece, an IP banned (patch 0009): logged at
// debug level upstream, which the board can't afford. Does nothing unless the
// firmware defines it (ESPTorrent puts them in its run log).
void a2_note(const char *fmt, ...) __attribute__((format(printf, 1, 2)));

// Bumped by the firmware each time Wi-Fi comes back (patch 0010), so every
// download announces at once instead of waiting out aria2's interval. Always 0
// unless the firmware defines it.
unsigned a2_net_epoch(void);

#ifdef __cplusplus
}
#endif
