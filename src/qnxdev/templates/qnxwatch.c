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
    /* Preferred: sysconf _SC_AVPHYS_PAGES (POSIX, present on QNX). */
    long pages = sysconf(_SC_AVPHYS_PAGES);
    long pagesz = sysconf(_SC_PAGESIZE);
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
    long phys_pages = sysconf(_SC_PHYS_PAGES);
    long pagesz = sysconf(_SC_PAGESIZE);
    long mem_total_kb = (phys_pages > 0 && pagesz > 0)
        ? (phys_pages * pagesz) / 1024 : -1;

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
