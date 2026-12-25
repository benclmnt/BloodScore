// SPDX-License-Identifier: MIT
// Samples the call stacks of the main thread of the program it is loaded into (tools/stacks.sh): about every millisecond
// a thread of its own stops the main thread and notes its program counter and the return addresses, by frame pointers.
// At exit they go to $STACKS_OUT. (Not with SIGPROF: macOS delivers that when the program next enters the kernel, so page
// faults seem to take all the time.)
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#include <mach/mach.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define DEPTH 128
#define SAMPLES 60000
static uintptr_t (*rows)[DEPTH];
static volatile unsigned count, done;
static thread_t target;
static uintptr_t top;

static void take(uintptr_t *row) {
    arm_thread_state64_t t;
    mach_msg_type_number_t size = ARM_THREAD_STATE64_COUNT;
    if (thread_get_state(target, ARM_THREAD_STATE64, (thread_state_t)&t, &size)) return;
    uintptr_t fp = t.__fp, low = t.__sp;
    int n = 0;
    row[n++] = t.__pc;
    while (n < DEPTH && fp >= low && fp + 16 <= top && fp % 8 == 0) {
        uintptr_t back = ((uintptr_t *)fp)[1] & 0x0000007fffffffffULL, next = ((uintptr_t *)fp)[0];
        if (!back) break;
        row[n++] = back - 4;
        if (next <= fp) break;
        fp = next;
    }
}

static void *watch(void *unused) {
    // Uneven steps, not to stay in time with what the program repeats.
    for (; !done && count < SAMPLES; usleep(700 + count * 137 % 500)) {
        if (thread_suspend(target)) break;
        take(rows[count]);
        thread_resume(target);
        count++;
    }
    return 0;
}

static void finish(void) {
    done = 1;
    FILE *f = fopen(getenv("STACKS_OUT"), "w");
    if (!f) return;
    // Inserted libraries can come before the program.
    unsigned main = 0;
    while (_dyld_get_image_header(main)->filetype != MH_EXECUTE) main++;
    fprintf(f, "%p\n", (void *)_dyld_get_image_header(main));
    for (unsigned i = 0, n = count; i < n; i++) {
        for (int j = 0; j < DEPTH && rows[i][j]; j++) fprintf(f, "%lx ", rows[i][j]);
        fprintf(f, "\n");
    }
    fclose(f);
}

__attribute__((constructor)) static void start(void) {
    if (!getenv("STACKS_OUT")) return;
    rows = calloc(SAMPLES, sizeof *rows);
    target = mach_thread_self();
    top = (uintptr_t)pthread_get_stackaddr_np(pthread_self());
    atexit(finish);
    pthread_t t;
    pthread_create(&t, 0, watch, 0);
}
