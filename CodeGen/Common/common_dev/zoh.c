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

/****************************************************************************
 * Name: zoh
 *
 * Description:
 *   Zero-order hold with a decimation factor N. The input is sampled on
 *   ticks 0, N, 2N, ... of the model's sample time and held in between,
 *   i.e. the output changes at Fs/N.
 *
 *   The input is sampled in CG_OUT (direct feedthrough, no extra delay),
 *   at most once per tick: CG_OUT of feedthrough blocks is called again
 *   during the continuous integration sub-steps, which must not resample.
 *   The tick counter advances in CG_STUPD, called once per tick.
 *
 *   realPar layout:
 *     [0] held value (output before the first sample)
 *
 *   intPar layout:
 *     [0] N        decimation factor (>= 1)
 *     [1] counter  ticks since the last sample, 0..N-1
 *     [2] sampled  1 once the input was sampled in the current tick
 *
 ****************************************************************************/

void zoh(int Flag, python_block *block)
{
  double *u = block->u[0];
  double *y = block->y[0];
  double *realPar = block->realPar;
  int *intPar = block->intPar;

  switch (Flag)
    {
      case CG_INIT:
        intPar[1] = 0;
        intPar[2] = 0;
        y[0] = realPar[0];
        break;
      case CG_OUT:
        if (intPar[1] == 0 && !intPar[2])
          {
            realPar[0] = u[0];
            intPar[2] = 1;
          }
        y[0] = realPar[0];
        break;
      case CG_STUPD:
        intPar[2] = 0;
        intPar[1]++;
        if (intPar[1] >= intPar[0])
          {
            intPar[1] = 0;
          }
        break;
      default:
        break;
    }
}
