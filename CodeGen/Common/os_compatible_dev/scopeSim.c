/*
Scope Sim: writes time and the inputs to a text data file, one row per
sample, so that the plotter can display them.

blk->str is "<codeName> <name0> <name1> ...". The file is
<PYSIM_RUN_DIR>/<codeName>.txt, or <codeName>.txt in the working directory
when PYSIM_RUN_DIR is not set.
*/

#include <pyblock.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

double get_run_time(void);

static void init(python_block *block)
{
  FILE *fp;
  char *names, *code, *rest;
  char *path;
  const char *dir = getenv("PYSIM_RUN_DIR");

  names = strdup(block->str);
  if (names == NULL) exit(1);
  code = names;
  rest = strchr(names, ' ');
  if (rest != NULL) *rest++ = '\0';

  if (dir == NULL || dir[0] == '\0') dir = ".";
  path = malloc(strlen(dir) + strlen(code) + 6);
  if (path == NULL) exit(1);
  sprintf(path, "%s/%s.txt", dir, code);

  fp = fopen(path, "w");
  if (fp == NULL)
    {
      fprintf(stderr, "scopeSim: cannot open %s\n", path);
      exit(1);
    }
  free(path);

  fprintf(fp, "# time");
  if (rest != NULL && rest[0] != '\0') fprintf(fp, " %s", rest);
  fprintf(fp, "\n");
  fflush(fp);
  free(names);
  block->ptrPar = fp;
}

static void inout(python_block *block)
{
  int i;
  FILE *fp = (FILE *) block->ptrPar;

  fprintf(fp, "%.12g", get_run_time());
  for (i = 0; i < block->nin; i++)
    {
      double *u = (double *) block->u[i];
      fprintf(fp, " %.12g", u[0]);
    }
  fprintf(fp, "\n");
  fflush(fp);
}

static void end(python_block *block)
{
  FILE *fp = (FILE *) block->ptrPar;
  if (fp != NULL) fclose(fp);
  block->ptrPar = NULL;
}

void scopeSim(int flag, python_block *block)
{
  if (flag == CG_OUT)
    inout(block);
  else if (flag == CG_END)
    end(block);
  else if (flag == CG_INIT)
    init(block);
}
