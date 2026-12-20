#ifndef PYSIM_FRAME_H
#define PYSIM_FRAME_H

/* Wire frame of the UDP/TCP sender blocks:
 *   5 bytes ASCII "pysim", 8 bytes double time, nin doubles.
 * Native byte order, no padding. Size is 13 + 8*nin.
 */

#include <stddef.h>
#include <string.h>

#define PYSIM_FRAME_MAGIC      "pysim"
#define PYSIM_FRAME_MAGIC_LEN  5
#define PYSIM_FRAME_HEADER_LEN 13

static inline size_t pysim_frame_size(int nin)
{
  return PYSIM_FRAME_HEADER_LEN + sizeof(double) * (size_t) nin;
}

static inline size_t pysim_frame_pack(char *buf, double t,
                                      const double *values, int nin)
{
  memcpy(buf, PYSIM_FRAME_MAGIC, PYSIM_FRAME_MAGIC_LEN);
  memcpy(buf + PYSIM_FRAME_MAGIC_LEN, &t, sizeof(double));
  memcpy(buf + PYSIM_FRAME_HEADER_LEN, values, sizeof(double) * (size_t) nin);
  return pysim_frame_size(nin);
}

#endif /* PYSIM_FRAME_H */
