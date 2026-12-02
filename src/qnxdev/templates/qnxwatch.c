/*
 * qnxwatch - a tiny system-health monitor for QNX SDP 8.0.
 *
 * Prints one sample per line: uptime, CPU count, total/free memory,
 * process count, and the OS identity from uname(2).
 *
 * Written in portable POSIX C on purpose: it builds with the QNX
 * toolchain (qcc -V gcc_ntoaarch64le / gcc_ntox86_64) AND with a plain
 * host gcc, so the same source can be smoke-tested on the Linux host
 * before it is ever deployed to a QNX target. On QNX, uname reports
 * sysname "QNX"; on Linux it reports "Linux" - that is how you tell
 * the host simulation apart from the real target run.
 *
 * Usage: qnxwatch [--once] [--interval N] [--count M] [--json]
 *   --once        print one sample and exit (default)
 *   --interval N  seconds between samples (default 1, with --count)
 *   --count M     print M samples then exit (default: run forever
 *                 when --interval is given without --count)
 *   --json        one JSON object per sample instead of text
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <dirent.h>
#include <ctype.h>
#include <sys/utsname.h>

#ifdef __QNX__
/* QNX 8.0: sysconf(_SC_PHYS_PAGES) and _SC_AVPHYS_PAGES return -1
 * (not implemented in QNX libc), and /proc/meminfo does not exist.
 * procnto publishes the same numbers in /proc/vm/stats as hex page
 * counts, e.g.:
 *   page_count=0x3ff7f (1023.496MB)
 *   pages_free=0x3381b (824.105MB)
 * Verified against `pidin info` on the live QSTI guest. */
static int qnx_vm_pages(long *total_pages, long *free_pages)
{
    FILE *f = fopen("/proc/vm/stats", "r");
    char line[256];
    long total = -1, free = -1;
    if (f == NULL)
        return -1;
    while (fgets(line, sizeof line, f) != NULL) {
        if (strncmp(line, "page_count=", 11) == 0)
            total = strtol(line + 11, NULL, 0);
        else if (strncmp(line, "pages_free=", 11) == 0)
            free = strtol(line + 11, NULL, 0);
    }
    fclose(f);
    if (total < 0 || free < 0)
        return -1;
    *total_pages = total;
    *free_pages = free;
    return 0;
}
#endif

static long count_processes(void)
{
    /* /proc lists one numeric directory per process on both QNX
     * Neutrino and Linux, so the same scan works on target and host. */
    DIR *d = opendir("/proc");
    long n = 0;
    struct dirent *e;
    if (d == NULL)
        return -1;
    while ((e = readdir(d)) != NULL) {
        if (isdigit((unsigned char)e->d_name[0]))
            n++;
    }
    closedir(d);
    return n;
}

static long mem_free_kb(void)
{
    long pagesz = sysconf(_SC_PAGESIZE);
#ifdef __QNX__
    /* Preferred on QNX: /proc/vm/stats (sysconf page counts
     * return -1 on QNX). */
    long total_pages, free_pages;
    if (qnx_vm_pages(&total_pages, &free_pages) == 0 && pagesz > 0)
        return (free_pages * pagesz) / 1024;
#endif
    /* Preferred on Linux/host: sysconf _SC_AVPHYS_PAGES. */
    long pages = sysconf(_SC_AVPHYS_PAGES);
    if (pages > 0 && pagesz > 0)
        return (pages * pagesz) / 1024;
    /* Fallback: Linux /proc/meminfo (absent on QNX, harmless to try). */
    FILE *f = fopen("/proc/meminfo", "r");
    if (f != NULL) {
        char line[256];
        long kb = -1;
        while (fgets(line, sizeof line, f) != NULL) {
            if (sscanf(line, "MemAvailable: %ld kB", &kb) == 1)
                break;
        }
        fclose(f);
        return kb;
    }
    return -1;
}

int main(int argc, char **argv)
{
    int json = 0, once = 1, count = 0, interval = 1;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--json") == 0)
            json = 1;
        else if (strcmp(argv[i], "--once") == 0)
            once = 1;
        else if (strcmp(argv[i], "--interval") == 0 && i + 1 < argc)
            interval = atoi(argv[++i]), once = 0;
        else if (strcmp(argv[i], "--count") == 0 && i + 1 < argc)
            count = atoi(argv[++i]);
        else if (strcmp(argv[i], "--help") == 0) {
            printf("usage: qnxwatch [--once] [--interval N] [--count M] [--json]\n");
            return 0;
        } else {
            fprintf(stderr, "qnxwatch: unknown argument '%s'\n", argv[i]);
            return 2;
        }
    }

    struct utsname u;
    if (uname(&u) != 0) {
        perror("uname");
        return 1;
    }
    long ncpu = sysconf(_SC_NPROCESSORS_ONLN);
    long pagesz = sysconf(_SC_PAGESIZE);
    long mem_total_kb = -1;
#ifdef __QNX__
    /* Preferred on QNX: /proc/vm/stats (sysconf page counts
     * return -1 on QNX). */
    long total_pages, free_pages;
    if (qnx_vm_pages(&total_pages, &free_pages) == 0 && pagesz > 0)
        mem_total_kb = (total_pages * pagesz) / 1024;
#endif
    if (mem_total_kb < 0) {
        long phys_pages = sysconf(_SC_PHYS_PAGES);
        if (phys_pages > 0 && pagesz > 0)
            mem_total_kb = (phys_pages * pagesz) / 1024;
    }

    int sample = 0;
    for (;;) {
        struct timespec ts;
        clock_gettime(CLOCK_MONOTONIC, &ts);
        long procs = count_processes();
        long free_kb = mem_free_kb();
        if (json) {
            printf("{\"sysname\":\"%s\",\"release\":\"%s\",\"machine\":\"%s\","
                   "\"uptime_s\":%lld,\"ncpu\":%ld,\"mem_total_kb\":%ld,"
                   "\"mem_free_kb\":%ld,\"processes\":%ld}\n",
                   u.sysname, u.release, u.machine,
                   (long long)ts.tv_sec, ncpu, mem_total_kb, free_kb, procs);
        } else {
            printf("[qnxwatch] sys=%s %s %s uptime=%llds cpus=%ld "
                   "mem=%ld/%ld KiB procs=%ld\n",
                   u.sysname, u.release, u.machine,
                   (long long)ts.tv_sec, ncpu, free_kb, mem_total_kb, procs);
        }
        fflush(stdout);
        sample++;
        if (once || (count > 0 && sample >= count))
            break;
        sleep((unsigned)interval);
    }
    return 0;
}
