/* SPDX-License-Identifier: GPL-2.0-or-later */
/* wsandbox (EXPERIMENTAL): run one program with fewer rights, using Landlock and seccomp.
 *
 *   wsandbox [--ro PATH]... [--rw PATH]... [--allow-net] [--max-procs N] [--] PROGRAM [ARG]...
 *
 * The program may read and execute the system directories, read the --ro paths, read and write (not execute)
 * the --rw paths, and nothing else in the file system. Without --allow-net it cannot create sockets.
 * Every setup step fails closed: if a restriction cannot be applied, the program is NOT run (exit 125).
 *
 * It is NOT a container. No PID or mount namespace: the program can still signal other processes of the same
 * user, and can change the metadata (chmod, timestamps) of files that user owns. See docs/design/SANDBOX.md. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/landlock.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

#if defined(__aarch64__)
#define AUDIT_ARCH_SELF AUDIT_ARCH_AARCH64
#elif defined(__x86_64__)
#define AUDIT_ARCH_SELF AUDIT_ARCH_X86_64
#else
#error "wsandbox: add the audit architecture for this target"
#endif

#define FS_READ   ((uint64_t)(LANDLOCK_ACCESS_FS_READ_FILE|LANDLOCK_ACCESS_FS_READ_DIR))
#define FS_RO     (FS_READ|(uint64_t)LANDLOCK_ACCESS_FS_EXECUTE)
#define FS_RW     (FS_READ|(uint64_t)(LANDLOCK_ACCESS_FS_WRITE_FILE|LANDLOCK_ACCESS_FS_TRUNCATE|LANDLOCK_ACCESS_FS_REMOVE_DIR| \
                   LANDLOCK_ACCESS_FS_REMOVE_FILE|LANDLOCK_ACCESS_FS_MAKE_DIR|LANDLOCK_ACCESS_FS_MAKE_REG|LANDLOCK_ACCESS_FS_MAKE_SOCK| \
                   LANDLOCK_ACCESS_FS_MAKE_FIFO|LANDLOCK_ACCESS_FS_MAKE_SYM|LANDLOCK_ACCESS_FS_REFER))
#define FS_FILE   ((uint64_t)(LANDLOCK_ACCESS_FS_EXECUTE|LANDLOCK_ACCESS_FS_READ_FILE|LANDLOCK_ACCESS_FS_WRITE_FILE|LANDLOCK_ACCESS_FS_TRUNCATE))
#define FS_ALL    (FS_RO|FS_RW|(uint64_t)(LANDLOCK_ACCESS_FS_MAKE_CHAR|LANDLOCK_ACCESS_FS_MAKE_BLOCK))

static void die(const char *what){ fprintf(stderr,"wsandbox: %s: %s; the program was NOT run\n",what,strerror(errno)); exit(125); }
static void usage(void){ fputs("usage: wsandbox [--ro PATH]... [--rw PATH]... [--allow-net] [--max-procs N] [--] PROGRAM [ARG]...\n(experimental: see docs/design/SANDBOX.md)\n",stderr); exit(2); }

/* Grant `access` beneath `path`. optional: a system path that may not exist on every image. */
static void allow(int ruleset,const char *path,uint64_t access,int optional){
  int fd=open(path,O_PATH|O_CLOEXEC);
  if(fd<0){ if(optional&&errno==ENOENT) return; die(path); }
  struct stat st; if(fstat(fd,&st)) die(path);
  if(!S_ISDIR(st.st_mode)) access&=FS_FILE;      /* the kernel rejects directory rights on a file */
  struct landlock_path_beneath_attr a={ .allowed_access=access, .parent_fd=fd };
  if(syscall(SYS_landlock_add_rule,ruleset,LANDLOCK_RULE_PATH_BENEATH,&a,0)) die(path);
  close(fd);
}

static void deny_syscalls(int allow_net){
  struct sock_filter f[32]; unsigned n=0;
#define ADD(...) do{ struct sock_filter i_=__VA_ARGS__; f[n++]=i_; }while(0)
#define DENY(nr) do{ ADD(BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,(unsigned)(nr),0,1)); ADD(BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM)); }while(0)
  ADD(BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,arch)));
  ADD(BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,AUDIT_ARCH_SELF,1,0));
  ADD(BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS));         /* a 32-bit syscall table would bypass the numbers below */
  ADD(BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,nr)));
#ifdef __x86_64__
  ADD(BPF_JUMP(BPF_JMP|BPF_JGE|BPF_K,0x40000000u,0,1));          /* x32 */
  ADD(BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS));
#endif
  if(!allow_net){ DENY(SYS_socket); }
  DENY(SYS_io_uring_setup);                                       /* would create sockets without socket() */
  DENY(SYS_ptrace);
  ADD(BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW));
  struct sock_fprog prog={ .len=(unsigned short)n, .filter=f };
  if(prctl(PR_SET_SECCOMP,SECCOMP_MODE_FILTER,&prog)) die("seccomp");
}

static void limit(int res,rlim_t v){
  struct rlimit r; if(getrlimit(res,&r)) die("getrlimit");
  if(r.rlim_max!=RLIM_INFINITY&&r.rlim_max<v) v=r.rlim_max;
  r.rlim_cur=r.rlim_max=v; if(setrlimit(res,&r)) die("setrlimit");
}

int main(int argc,char **argv){
  int allow_net=0,i; unsigned long procs=128;   /* 0 = leave the process limit as it is */
  for(i=1;i<argc&&argv[i][0]=='-';i++){
    if(!strcmp(argv[i],"--")){ i++; break; }
    if(!strcmp(argv[i],"--allow-net")) allow_net=1;
    else if((!strcmp(argv[i],"--ro")||!strcmp(argv[i],"--rw"))&&i+1<argc) i++;
    else if(!strcmp(argv[i],"--max-procs")&&i+1<argc){
      char *end; const char *v=argv[++i]; errno=0; procs=strtoul(v,&end,10);
      if(v[0]<'0'||v[0]>'9'||*end||errno) usage(); }
    else usage();
  }
  if(i>=argc) usage();
  if(getuid()==0||geteuid()==0){ fputs("wsandbox: refusing to run as root: these restrictions do not contain root; the program was NOT run\n",stderr); return 125; }
  long abi=syscall(SYS_landlock_create_ruleset,0,0,LANDLOCK_CREATE_RULESET_VERSION);
  if(abi<0) die("this kernel has no Landlock");
  if(abi<3){ errno=ENOTSUP; die("Landlock ABI 3 (truncate control) is needed"); }
  struct landlock_ruleset_attr attr={ .handled_access_fs=FS_ALL };
  int rs=(int)syscall(SYS_landlock_create_ruleset,&attr,sizeof attr,0);
  if(rs<0) die("landlock ruleset");
  static const char *const sys[]={ "/bin","/sbin","/usr","/lib","/lib64","/etc" };
  for(unsigned k=0;k<sizeof sys/sizeof *sys;k++) allow(rs,sys[k],FS_RO,1);
  allow(rs,"/dev/null",FS_READ|FS_FILE,1); allow(rs,"/dev/zero",FS_READ,1); allow(rs,"/dev/urandom",FS_READ,1);
  for(int k=1;k<i;k++){
    if(!strcmp(argv[k],"--ro")){ allow(rs,argv[k+1],FS_RO,0); k++; }
    else if(!strcmp(argv[k],"--rw")){ allow(rs,argv[k+1],FS_RW,0); k++; }
  }
  if(prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)) die("no_new_privs");
  if(syscall(SYS_landlock_restrict_self,rs,0)) die("landlock restrict");
  close(rs);
  /* an inherited descriptor (a socket, an open directory) would reach past both filters */
  if(syscall(SYS_close_range,3u,~0u,0u)) die("close_range");
  limit(RLIMIT_CORE,0); limit(RLIMIT_NOFILE,256); 
  if(procs) limit(RLIMIT_NPROC,(rlim_t)procs);      /* counts ALL processes and threads of this user, not only the sandbox */
  deny_syscalls(allow_net);
  execvp(argv[i],argv+i);
  fprintf(stderr,"wsandbox: cannot run %s: %s\n",argv[i],strerror(errno));
  return errno==ENOENT?127:126;
}
