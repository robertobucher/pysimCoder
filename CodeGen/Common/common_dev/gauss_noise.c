/*
COPYRIGHT (C) 2026  Stepan Pressl

This library is free software; you can redistribute it and/or
modify it under the terms of the GNU Lesser General Public
License as published by the Free Software Foundation; either
version 2 of the License, or (at your option) any later version.

This library is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
Lesser General Public License for more details.

You should have received a copy of the GNU Lesser General Public
License along with this library; if not, write to the Free Software
Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA 02111-1307 USA.
*/

#include <pyblock.h>
#include <math.h>
#include <stdint.h>

#ifndef M_PI
#define M_PI 3.1415926535897932384626433832795029
#endif

/****************************************************************************
 * Name: gauss_noise
 *
 * Description:
 *   Gaussian white noise, y = mean + std * N(0,1), one new sample per
 *   tick of the model's sample time.
 *
 *   Uniform numbers come from splitmix64, normal ones from the Box-Muller
 *   transform (two normals per pair of uniforms, the second one is kept
 *   for the next tick). The sequence is fully determined by the seed.
 *
 *   The block has no inputs, so its CG_OUT is called once per tick only
 *   (not again in the continuous integration sub-steps).
 *
 *   realPar layout:
 *     [0] mean
 *     [1] std    standard deviation
 *     [2] spare  second Box-Muller sample
 *
 *   intPar layout:
 *     [0] seed
 *     [1] state, low 32 bits
 *     [2] state, high 32 bits
 *     [3] has_spare  1 if realPar[2] holds an unused sample
 *
 ****************************************************************************/

#define GN_MEAN   0
#define GN_STD    1
#define GN_SPARE  2

#define GN_SEED   0
#define GN_ST_LO  1
#define GN_ST_HI  2
#define GN_HAS_SP 3

static uint64_t get_state(python_block *block)
{
  return ((uint64_t)(uint32_t) block->intPar[GN_ST_HI] << 32) |
          (uint64_t)(uint32_t) block->intPar[GN_ST_LO];
}

static void set_state(python_block *block, uint64_t s)
{
  block->intPar[GN_ST_LO] = (int)(uint32_t) s;
  block->intPar[GN_ST_HI] = (int)(uint32_t)(s >> 32);
}

/* Uniform number in (0, 1], never 0 so log() is finite */

static double uniform(python_block *block)
{
  uint64_t s = get_state(block) + 0x9E3779B97F4A7C15ULL;
  uint64_t z = s;

  set_state(block, s);

  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
  z = z ^ (z >> 31);

  return ((double)(z >> 11) + 1.0) * (1.0 / 9007199254740992.0);
}

static double normal(python_block *block)
{
  double *realPar = block->realPar;
  int *intPar = block->intPar;
  double r;
  double phi;

  if (intPar[GN_HAS_SP])
    {
      intPar[GN_HAS_SP] = 0;
      return realPar[GN_SPARE];
    }

  r = sqrt(-2.0 * log(uniform(block)));
  phi = 2.0 * M_PI * uniform(block);

  realPar[GN_SPARE] = r * sin(phi);
  intPar[GN_HAS_SP] = 1;

  return r * cos(phi);
}

void gauss_noise(int Flag, python_block *block)
{
  double *y = block->y[0];
  double *realPar = block->realPar;

  switch (Flag)
    {
      case CG_INIT:
        set_state(block, (uint64_t)(uint32_t) block->intPar[GN_SEED]);
        block->intPar[GN_HAS_SP] = 0;
        y[0] = realPar[GN_MEAN];
        break;
      case CG_OUT:
        y[0] = realPar[GN_MEAN] + realPar[GN_STD] * normal(block);
        break;
      case CG_END:
        y[0] = 0.0;
        break;
      default:
        break;
    }
}
