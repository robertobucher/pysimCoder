/* Test driver: runs Scope Sim with 2 inputs, 3 samples. */
#include <pyblock.h>

void scopeSim(int flag, python_block *block);

static double t;
double get_run_time(void) { return t; }

int main(void)
{
  int k;
  double u0, u1;
  void *u[2] = { &u0, &u1 };
  python_block blk = {0};
  char str[] = "Scope_Sim_0 a b";

  blk.nin = 2;
  blk.u = u;
  blk.str = str;

  scopeSim(CG_INIT, &blk);
  for (k = 0; k < 3; k++)
    {
      t = k * 0.5;
      u0 = k;
      u1 = 2 * k;
      scopeSim(CG_OUT, &blk);
    }
  scopeSim(CG_END, &blk);
  return 0;
}
