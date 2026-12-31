/* SPDX-License-Identifier: GPL-2.0-or-later */
/* wrathinit - PID 1 for WrathOS. Privacy-first: RAM-only, network off by default,
   hardened sysctls, random hostname/MAC, unprivileged no_new_privs session. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <grp.h>
#include <dirent.h>
#include <poll.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <sys/prctl.h>
#include <sys/ioctl.h>
#include <sys/reboot.h>
#include <sys/random.h>
#include <termios.h>
#include <arpa/inet.h>

/* Shutdown requests (BusyBox halt/poweroff/reboot send USR1/USR2/TERM to PID 1) and SIGCHLD are kept
   BLOCKED except inside sigsuspend()/ppoll(), which unblock them atomically. That closes the classic
   "check the flag, then go to sleep" race in which a signal arrives in between and is lost. */
static volatile sig_atomic_t want = 0;
static sigset_t wait_mask;               /* signal mask to sleep with (shutdown signals unblocked) */
static char cmdline[2048];               /* arm64 COMMAND_LINE_SIZE: late arguments (admin, net=on) must not be cut off */

static void wr(const char *p, const char *v){ int f=open(p,O_WRONLY); if(f>=0){ if(write(f,v,strlen(v))<0){} close(f);} }
static int karg(const char *k, char *out, size_t n){
  size_t kl=strlen(k); char *p=cmdline;
  while(*p){ while(*p==' ')p++; if(!strncmp(p,k,kl)&&(p[kl]=='='||p[kl]==' '||!p[kl])){
      if(p[kl]=='='){ p+=kl+1; size_t i=0; while(*p&&*p!=' '&&i<n-1) out[i++]=*p++; out[i]=0; } else out[0]=0; return 1; }
    while(*p&&*p!=' ')p++; }
  return 0; }
static void on_sig(int s){ want = s; }
static void on_chld(int s){ (void)s; }   /* only needs to exist so SIGCHLD wakes sigsuspend()/ppoll() */
static void reopen_console(void){ int t=open("/dev/console",O_RDWR|O_NOCTTY); if(t>=0){ dup2(t,0); dup2(t,1); dup2(t,2); if(t>2) close(t); } }
static void say(const char *s){ if(write(1,s,strlen(s))<0){} }
static void down(unsigned cmd);
/* Returns 0 if dst is mounted afterwards (EBUSY = already mounted, e.g. by CONFIG_DEVTMPFS_MOUNT), -1 otherwise. */
static int mnt(const char *src,const char *dst,const char *fs,unsigned long fl,const char *opt){
  mkdir(dst,0755);
  if(mount(src,dst,fs,fl,opt)&&errno!=EBUSY){ int e=errno; say("[mount] FAILED "); say(dst); say(": "); say(strerror(e)); say("\n"); return -1; }
  return 0; }
/* Mounts the privacy/security model depends on (hidepid /proc, /sys, /dev, private tmpfs for /tmp and the
   user's home). Continuing without them would silently run a weaker system than the one documented, and a
   PID 1 must not exit (kernel panic), so: say why, give the console time to flush, power off. */
static void need(int rc,const char *dst){
  if(rc==0) return;
  say("[fatal] mandatory mount "); say(dst); say(" failed: refusing to run with reduced isolation. Powering off.\n");
  sync(); sleep(3); down(RB_POWER_OFF); }

/* Hex of `bytes` random bytes into o. Returns 0 on success, -1 if no randomness could be obtained
   (o is then ""). Never leaves uninitialised stack bytes in the result. */
static int randhex(char *o,int bytes){
  unsigned char b[16]; int got=0; memset(b,0,sizeof b); o[0]=0;
  if(bytes<1||bytes>(int)sizeof b) return -1;
  while(got<bytes){ ssize_t n=getrandom(b+got,(size_t)(bytes-got),0); if(n>0) got+=(int)n; else if(n<0&&errno==EINTR) continue; else break; }
  if(got<bytes){ int f=open("/dev/urandom",O_RDONLY);
    if(f>=0){ while(got<bytes){ ssize_t n=read(f,b+got,(size_t)(bytes-got)); if(n>0) got+=(int)n; else if(n<0&&errno==EINTR) continue; else break; } close(f); } }
  if(got<bytes) return -1;
  for(int i=0;i<bytes;i++) sprintf(o+2*i,"%02x",b[i]);
  return 0; }

/* Per-interface knobs. 'accept_redirects' (and friends) are OR-ed between conf/all and conf/<iface> on a
   non-forwarding host, so writing only conf/all leaves every real interface (and 'default') unprotected. */
static void conf_dir(const char *dir,const char *const kv[][2],size_t n){
  DIR *d=opendir(dir); if(!d) return;
  for(struct dirent *e; (e=readdir(d)); ){ if(e->d_name[0]=='.') continue;
    for(size_t i=0;i<n;i++){ char p[256]; if(snprintf(p,sizeof p,"%s/%s/%s",dir,e->d_name,kv[i][0])<(int)sizeof p) wr(p,kv[i][1]); } }
  closedir(d); }
static void harden(void){
  static const char *const v4[][2]={{"accept_redirects","0"},{"send_redirects","0"},{"secure_redirects","0"},{"accept_source_route","0"},{"rp_filter","1"}};
  static const char *const v6[][2]={{"accept_redirects","0"},{"accept_ra","0"},{"accept_source_route","0"}};
  wr("/proc/sys/kernel/kptr_restrict","2"); wr("/proc/sys/kernel/dmesg_restrict","1");
  wr("/proc/sys/kernel/randomize_va_space","2"); wr("/proc/sys/kernel/yama/ptrace_scope","3");
  /* a 0-byte write to a sysctl is a no-op in the kernel, so "" can never disable core dumps; pipe them to /bin/false */
  wr("/proc/sys/fs/suid_dumpable","0"); wr("/proc/sys/kernel/core_pattern","|/bin/false");
  wr("/proc/sys/fs/protected_symlinks","1"); wr("/proc/sys/fs/protected_hardlinks","1");
  wr("/proc/sys/fs/protected_fifos","2"); wr("/proc/sys/fs/protected_regular","2");
  wr("/proc/sys/kernel/perf_event_paranoid","3"); wr("/proc/sys/net/ipv4/tcp_syncookies","1");
  wr("/proc/sys/net/ipv4/icmp_echo_ignore_all","1");
  conf_dir("/proc/sys/net/ipv4/conf",v4,sizeof v4/sizeof *v4);
  conf_dir("/proc/sys/net/ipv6/conf",v6,sizeof v6/sizeof *v6);
}
/* A resolver must be a real, non-zero IPv4 or IPv6 address (strspn over hex digits accepted "dead", "...." and "999.1.1.1"). */
static int valid_dns(const char *s){
  unsigned char b[16]; int n=0;
  if(inet_pton(AF_INET,s,b)==1) n=4; else if(inet_pton(AF_INET6,s,b)==1) n=16; else return 0;
  for(int i=0;i<n;i++) if(b[i]) return 1;
  return 0; }
static void setup_net(void){
  char v[64]; if(!karg("net",v,sizeof v)||strcmp(v,"on")){ say("[net] OFF (default) - boot with net=on to enable\n"); return; }
  char r[16], mac[32];
  if(randhex(r,6)){ say("[net] no randomness for a random MAC: staying OFFLINE\n"); return; }   /* never use a predictable MAC */
  unsigned b0=(unsigned)strtoul((char[]){r[0],r[1],0},0,16); b0=(b0|2)&~1u;
  snprintf(mac,sizeof mac,"%02x:%c%c:%c%c:%c%c:%c%c:%c%c",b0,r[2],r[3],r[4],r[5],r[6],r[7],r[8],r[9],r[10],r[11]);
  char c[160]; snprintf(c,sizeof c,"ip link set eth0 address %s && ip link set eth0 up && ip link set lo up",mac);
  if(system(c)){ say("[net] no eth0\n"); return; }
  /* dns=off, or a non-empty dns= that is not an address, means NO resolver. Falling back to the default would send every
     looked-up name to a third party the user was trying not to use. Without any dns= the default applies. */
  char dns[64]="9.9.9.9", dv[64];
  if(karg("dns",dv,sizeof dv)){
    if(!dv[0]) say("[net] empty dns= (using 9.9.9.9)\n");              /* no choice expressed: the default stands */
    else if(valid_dns(dv)) snprintf(dns,sizeof dns,"%s",dv);
    else { dns[0]=0; if(strcmp(dv,"off")) say("[net] invalid dns=: NO resolver configured (give an address, or remove dns=)\n"); } }
  FILE *f=fopen("/etc/resolv.conf","w"); if(f){ if(dns[0]) fprintf(f,"nameserver %s\n",dns); else fputs("# no resolver (dns=off or invalid dns=)\n",f); fclose(f); }
  /* No -q: after the first lease udhcpc daemonizes and keeps renewing it (-q would exit and let the lease lapse).
     -n: still fail fast if there is no answer, so the message below is truthful.
     udhcpc exec()s the script itself; archives and Android storage drop mode bits, so do not trust them */
  if(access("/etc/udhcpc.script",X_OK)) chmod("/etc/udhcpc.script",0755);
  if(system("udhcpc -i eth0 -n -p /run/udhcpc.pid -s /etc/udhcpc.script >/dev/null 2>&1")){
    say("[net] DHCP FAILED: eth0 is up (random MAC "); say(mac); say(") but has NO address or route\n"); return; }
  say("[net] ON, random MAC "); say(mac); say(", DNS "); say(dns[0]?dns:"off"); say("\n");
}
static void down(unsigned cmd){
  reopen_console(); say("\nShutting down. RAM-only system: nothing was written to disk.\n");
  sync(); kill(-1,SIGTERM); sleep(1); kill(-1,SIGKILL); sync(); reboot((int)cmd);
  for(;;) pause();
}
static void check_want(void){
  if(want==SIGUSR2) down(RB_POWER_OFF);
  if(want==SIGUSR1) down(RB_HALT_SYSTEM);
  if(want==SIGTERM) down(RB_AUTOBOOT);
}
/* 'admin' alone, or admin=1|on|yes|true, enables the root shell. Anything else (admin=0, admin=off, ...)
   must NOT: fail closed. */
static int is_admin(void){
  char v[8]; if(!karg("admin",v,sizeof v)) return 0;
  return !v[0]||!strcmp(v,"1")||!strcmp(v,"on")||!strcmp(v,"yes")||!strcmp(v,"true");
}
static void session(int admin){
  pid_t p=fork();
  if(p<0){ say("[init] fork failed, retrying\n"); sleep(1); return; }
  if(p){ for(;;){ pid_t w;
      while((w=waitpid(-1,0,WNOHANG))>0) if(w==p) return;      /* also reaps orphans reparented to us */
      if(w<0&&errno==ECHILD) return;
      if(want) return;
      sigsuspend(&wait_mask); } }                              /* atomic unblock+sleep: wakes on SIGCHLD or a shutdown request */
  /* ---- child: becomes the user's login shell ---- */
  sigprocmask(SIG_SETMASK,&wait_mask,0);
  /* Ignored signals survive execve(): never hand the shell (and everything it runs) an ignored SIGINT. */
  for(int s=1;s<32;s++) if(s!=SIGKILL&&s!=SIGSTOP) signal(s,SIG_DFL);
  setsid(); int t=open("/dev/console",O_RDWR); if(t>=0){ dup2(t,0); dup2(t,1); dup2(t,2); if(t>2) close(t); } ioctl(0,TIOCSCTTY,1);
  const char *term=getenv("TERM"); char tb[64]; snprintf(tb,sizeof tb,"TERM=%s",term?term:"xterm-256color");
  if(!admin){ /* fail closed: never fall through to a root shell */
    if(setgroups(0,0)||setgid(1000)||setuid(1000)||prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)||getuid()!=1000||setuid(0)==0){ say("[fatal] privilege drop failed\n"); _exit(111); } }
  char *env[]={ "PATH=/bin:/sbin:/usr/bin:/usr/sbin", admin?"HOME=/root":"HOME=/home/user", admin?"USER=root":"USER=user", tb, "LANG=C", 0 };
  if(chdir(admin?"/root":"/home/user")){} char *av[]={ "-sh", 0 }; execve("/bin/sh",av,env); _exit(127);
}
static unsigned eof_wait=1;               /* seconds to wait after a console EOF: doubles up to 32 */
/* Wait for a key at the power menu. Returns the key, or 0 on a shutdown request / EOF. Shutdown signals are
   only delivered inside ppoll(), atomically, so one arriving while the menu is up is never swallowed. */
static int menu_key(void){
  struct termios o,n; int tt=!tcgetattr(0,&o), c=0; struct pollfd pfd={0,POLLIN,0};
  if(tt){ n=o; n.c_lflag&=~(tcflag_t)(ICANON|ECHO); n.c_cc[VMIN]=1; n.c_cc[VTIME]=0; tcsetattr(0,TCSANOW,&n); }
  for(;;){
    while(waitpid(-1,0,WNOHANG)>0);                            /* reap orphans of the finished session while idle */
    if(want) break;
    int r=ppoll(&pfd,1,0,&wait_mask);
    if(r<0){ if(errno==EINTR) continue; break; }
    if(r>0){ char ch; ssize_t k=read(0,&ch,1);
      if(k==1){ c=(unsigned char)ch; eof_wait=1; break; }
      if(k<0&&errno==EINTR) continue;
      /* EOF/error on the console: back off instead of respawning a shell every second. ppoll, not sleep,
         so that a shutdown request still arrives at once. */
      struct timespec ts={eof_wait,0}; ppoll(0,0,&ts,&wait_mask); if(eof_wait<32) eof_wait*=2;
      break; }
  }
  if(tt) tcsetattr(0,TCSANOW,&o);
  return c;
}
int main(void){
  struct sigaction sa; memset(&sa,0,sizeof sa); sa.sa_handler=on_sig;
  sigaction(SIGUSR1,&sa,0); sigaction(SIGUSR2,&sa,0); sigaction(SIGTERM,&sa,0);
  sa.sa_handler=on_chld; sa.sa_flags=SA_NOCLDSTOP; sigaction(SIGCHLD,&sa,0);
  /* No signal(SIGINT,SIG_IGN) here: the kernel already drops default-action signals aimed at PID 1,
     and an ignored SIGINT would be inherited by the user's shell and every command it runs. */
  umask(077);
  need(mnt("proc","/proc","proc",MS_NOSUID|MS_NODEV|MS_NOEXEC,"hidepid=2"),"/proc");
  need(mnt("sysfs","/sys","sysfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,0),"/sys");
  need(mnt("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,"mode=0755"),"/dev");
  mnt("devpts","/dev/pts","devpts",MS_NOSUID|MS_NOEXEC,"mode=0620,ptmxmode=0666");
  mnt("tmpfs","/dev/shm","tmpfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,"size=16m,mode=1777");
  need(mnt("tmpfs","/tmp","tmpfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,"size=64m,mode=1777"),"/tmp");
  mnt("tmpfs","/run","tmpfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,"size=8m,mode=0755");
  need(mnt("tmpfs","/home/user","tmpfs",MS_NOSUID|MS_NODEV,"size=128m,mode=0700,uid=1000,gid=1000"),"/home/user");
  int fd=open("/dev/console",O_RDWR); if(fd>=0){ dup2(fd,0); dup2(fd,1); dup2(fd,2); if(fd>2) close(fd); }
  fd=open("/proc/cmdline",O_RDONLY); if(fd>=0){ ssize_t n=read(fd,cmdline,sizeof cmdline-1); if(n>0){ cmdline[n]=0; char*nl=strchr(cmdline,'\n'); if(nl)*nl=0; } close(fd); }
  harden();
  char h[32],r[8]; if(randhex(r,3)){ say("[boot] WARNING: no randomness for a random hostname\n"); snprintf(r,sizeof r,"000000"); }
  snprintf(h,sizeof h,"wrath-%s",r); if(sethostname(h,strlen(h))){}
  say("\n\x1b[1;36mWrathOS 1.3-dev\x1b[0m  Linux + wrathinit  (privacy-first, RAM-only)\n");
  say("[boot] hostname "); say(h); say("\n"); setup_net();
  int admin=is_admin();
  say(admin?"[user] ADMIN mode (root shell)\n":"[user] unprivileged session, no_new_privs set. Type 'privacy' for report.\n\n");
  /* From here on, shutdown requests and SIGCHLD are only delivered inside sigsuspend()/ppoll(). */
  sigset_t blk; sigemptyset(&blk); sigaddset(&blk,SIGUSR1); sigaddset(&blk,SIGUSR2); sigaddset(&blk,SIGTERM); sigaddset(&blk,SIGCHLD);
  sigprocmask(SIG_BLOCK,&blk,&wait_mask);
  for(;;){
    if(!want) session(admin);
    reopen_console(); check_want();
    say("\n[Enter] new session   [p] power off   [r] reboot > ");
    int c=menu_key(); check_want();
    if(c=='p'||c=='P') down(RB_POWER_OFF);
    if(c=='r'||c=='R') down(RB_AUTOBOOT);
  }
}
