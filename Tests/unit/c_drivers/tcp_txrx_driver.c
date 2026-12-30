/* Test driver: runs the block with 2 inputs, 5 samples. argv[1] is the port. */
#include <stdlib.h>
#include <pyblock.h>

void TCPsocketTxRx(int flag, python_block *block);

static double t;
double get_run_time(void) { return t; }

int main(int argc, char **argv)
{
  int k;
  double u0, u1;
  void *u[2] = { &u0, &u1 };
  int intPar[2] = { 0, 0 };
  python_block blk = {0};
  char ip[] = "127.0.0.1";

  if (argc < 2) return 2;
  intPar[0] = atoi(argv[1]);
  blk.nin = 2;
  blk.u = u;
  blk.intPar = intPar;
  blk.intParNum = 2;
  blk.str = ip;

  TCPsocketTxRx(CG_INIT, &blk);
  for (k = 0; k < 5; k++)
    {
      t = k * 0.1;
      u0 = k;
      u1 = -k;
      TCPsocketTxRx(CG_OUT, &blk);
    }
  TCPsocketTxRx(CG_END, &blk);
  return 0;
}
