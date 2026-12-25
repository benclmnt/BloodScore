// SPDX-License-Identifier: MIT
// Injected by memory.sh: every ms the footprint, what is resident, and what blocks are in use; at the end their sizes.
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <pthread.h>
#include <stdatomic.h>
#include <mach/mach.h>
#include <mach/mach_time.h>
#include <malloc/malloc.h>
static atomic_long live,big,hist_live[40],hist_total[40];
static int cls(size_t n){int c=0;while(n>>=1)c++;return c;}
static void add(size_t n){atomic_fetch_add(&live,n);if(n>=1<<15)atomic_fetch_add(&big,n);atomic_fetch_add(&hist_live[cls(n)],n);atomic_fetch_add(&hist_total[cls(n)],n);}
static void sub(size_t n){atomic_fetch_sub(&live,n);if(n>=1<<15)atomic_fetch_sub(&big,n);atomic_fetch_sub(&hist_live[cls(n)],n);}
static void*my_malloc(size_t n){void*p=malloc(n);if(p)add(malloc_size(p));return p;}
static void*my_calloc(size_t a,size_t b){void*p=calloc(a,b);if(p)add(malloc_size(p));return p;}
static void*my_aligned(size_t a,size_t n){void*p=aligned_alloc(a,n);if(p)add(malloc_size(p));return p;}
static int my_memalign(void**o,size_t a,size_t n){int r=posix_memalign(o,a,n);if(!r)add(malloc_size(*o));return r;}
static void*my_realloc(void*q,size_t n){size_t o=q?malloc_size(q):0;void*p=realloc(q,n);if(p){if(o)sub(o);add(malloc_size(p));}return p;}
static void my_free(void*p){if(p)sub(malloc_size(p));free(p);}
#define I(a,b) __attribute__((used,section("__DATA,__interpose"))) static struct{const void*x,*y;}i_##b={a,b};
I(my_malloc,malloc)I(my_calloc,calloc)I(my_realloc,realloc)I(my_free,free)I(my_aligned,aligned_alloc)I(my_memalign,posix_memalign)
static double now(){static mach_timebase_info_data_t t;if(!t.denom)mach_timebase_info(&t);return mach_absolute_time()*1e-6*t.numer/t.denom;}
static double t0;static struct{float t,f,r,l,b;}S[4000];static int ns;
static long peak;static long at_peak[40];
static void one(){task_vm_info_data_t v;mach_msg_type_number_t c=TASK_VM_INFO_COUNT;task_info(mach_task_self(),TASK_VM_INFO,(task_info_t)&v,&c);
long l=live;if(l>peak){peak=l;for(int i=0;i<40;i++)at_peak[i]=hist_live[i];}
if(ns<4000){S[ns].t=now()-t0;S[ns].f=v.phys_footprint/1e6;S[ns].r=v.resident_size/1e6;S[ns].l=l/1e6;S[ns].b=big/1e6;ns++;}}
static void*loop(void*_){for(;;){one();usleep(1000);}}
__attribute__((constructor))static void go(){t0=now();pthread_t p;pthread_create(&p,0,loop,0);}
__attribute__((destructor))static void end(){one();FILE*f=fopen(getenv("MEM_OUT"),"w");if(!f)return;fprintf(f,"ms foot rss live live>=32K\n");int st=ns/45+1;for(int i=0;i<ns;i+=st)fprintf(f,"%5.0f %5.0f %5.0f %5.0f %5.0f\n",S[i].t,S[i].f,S[i].r,S[i].l,S[i].b);
fprintf(f,"size: live at peak, ever allocated (MB)\n");for(int i=0;i<40;i++)if(hist_total[i]>1000000)fprintf(f,"2^%d %.1f %.1f\n",i,at_peak[i]/1e6,hist_total[i]/1e6);fclose(f);}
