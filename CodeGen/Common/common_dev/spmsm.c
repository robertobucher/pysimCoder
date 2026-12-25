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

#ifndef M_PI
#define M_PI 3.1415926535897932384626433832795029
#endif

/****************************************************************************
 * Name: spmsm
 *
 * Description:
 *   Non-salient surface PMSM (L2 = 0) modelled in the abc frame.
 *
 *   State x = [ia, ib, we, th_e], ic = -ia - ib.
 *
 *     dia/dt  = -Rs/Ls*ia + phi_f/Ls*we*sin(th_e)        + (2va - vb - vc)/(3Ls)
 *     dib/dt  = -Rs/Ls*ib + phi_f/Ls*we*sin(th_e - 2pi/3) + (2vb - va - vc)/(3Ls)
 *     dwe/dt  = sqrt(3)*P^2*phi_f/(4J) * [ia*cos(th_e + pi/3) + ib*cos(th_e)]
 *               - B/J*we - P/(2J)*TL
 *     dth_e/dt = we
 *
 *   Integrated with forward Euler, step h.
 *
 *   Inputs:  u[0] va, u[1] vb, u[2] vc, u[3] TL, u[4] J
 *   Outputs: y[0] ia, y[1] ib, y[2] ic, y[3] we, y[4] th_e (wrapped to [0, 2pi))
 *
 *   realPar layout:
 *     [0] h      sample time (filled in by the code generator)
 *     [1] Rs     stator resistance
 *     [2] Ls     synchronous inductance, Ls = Lsigma + 3/2*L0
 *     [3] phi_f  permanent magnet flux
 *     [4] P      number of poles
 *     [5] B      viscous friction
 *     [6] ia     state (initial value on start)
 *     [7] ib     state (initial value on start)
 *     [8] we     state (initial value on start)
 *     [9] th_e   state (initial value on start)
 *
 ****************************************************************************/

#define SPMSM_H      0
#define SPMSM_RS     1
#define SPMSM_LS     2
#define SPMSM_PHI_F  3
#define SPMSM_P      4
#define SPMSM_B      5
#define SPMSM_IA     6
#define SPMSM_IB     7
#define SPMSM_WE     8
#define SPMSM_TH     9

static void inout(python_block *block)
{
  double *realPar = block->realPar;
  double ia = realPar[SPMSM_IA];
  double ib = realPar[SPMSM_IB];

  ((double *) block->y[0])[0] = ia;
  ((double *) block->y[1])[0] = ib;
  ((double *) block->y[2])[0] = -ia - ib;
  ((double *) block->y[3])[0] = realPar[SPMSM_WE];
  ((double *) block->y[4])[0] = realPar[SPMSM_TH];
}

static void update(python_block *block)
{
  double *realPar = block->realPar;

  double h     = realPar[SPMSM_H];
  double Rs    = realPar[SPMSM_RS];
  double Ls    = realPar[SPMSM_LS];
  double phi_f = realPar[SPMSM_PHI_F];
  double P     = realPar[SPMSM_P];
  double B     = realPar[SPMSM_B];

  double ia = realPar[SPMSM_IA];
  double ib = realPar[SPMSM_IB];
  double we = realPar[SPMSM_WE];
  double th = realPar[SPMSM_TH];

  double va = ((double *) block->u[0])[0];
  double vb = ((double *) block->u[1])[0];
  double vc = ((double *) block->u[2])[0];
  double TL = ((double *) block->u[3])[0];
  double J  = ((double *) block->u[4])[0];

  double k = sqrt(3.0) * P * P * phi_f / (4.0 * J);

  double dia = -Rs / Ls * ia + phi_f / Ls * we * sin(th)
               + (2.0 * va - vb - vc) / (3.0 * Ls);
  double dib = -Rs / Ls * ib + phi_f / Ls * we * sin(th - 2.0 * M_PI / 3.0)
               + (2.0 * vb - va - vc) / (3.0 * Ls);
  double dwe = k * (ia * cos(th + M_PI / 3.0) + ib * cos(th))
               - B / J * we - P / (2.0 * J) * TL;
  double dth = we;

  /* Forward Euler */

  ia += h * dia;
  ib += h * dib;
  we += h * dwe;
  th += h * dth;

  /* Keep the electrical angle in [0, 2pi) */

  th = fmod(th, 2.0 * M_PI);
  if (th < 0.0)
    {
      th += 2.0 * M_PI;
    }

  realPar[SPMSM_IA] = ia;
  realPar[SPMSM_IB] = ib;
  realPar[SPMSM_WE] = we;
  realPar[SPMSM_TH] = th;
}

void spmsm(int Flag, python_block *block)
{
  switch (Flag)
    {
      case CG_INIT:
      case CG_OUT:
        inout(block);
        break;
      case CG_STUPD:
        update(block);
        break;
      default:
        break;
    }
}
