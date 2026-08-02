/* Minimal freestanding helpers emitted by common C compiler transformations. */

#include <stddef.h>

void *memset(void *destination, int value, size_t count) {
    unsigned char *bytes = (unsigned char *)destination;
    while (count-- != 0u) {
        *bytes++ = (unsigned char)value;
    }
    return destination;
}

void *memcpy(void *destination, const void *source, size_t count) {
    unsigned char *dst = (unsigned char *)destination;
    const unsigned char *src = (const unsigned char *)source;
    while (count-- != 0u) {
        *dst++ = *src++;
    }
    return destination;
}
