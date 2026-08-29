#ifndef FROG_STDIO_H
#define FROG_STDIO_H

// Small application-facing console facade. scanf currently accepts one
// width-bounded %s conversion, which is sufficient for the name example.
void frog_stdio_init(void);
int printf(const char *format, ...);
int scanf(const char *format, ...);

#endif /* FROG_STDIO_H */
