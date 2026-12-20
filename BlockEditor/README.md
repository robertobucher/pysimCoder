# BlockEditor

This folder contains some utilities related to pysimCoder,

  * defBlocks.py is an application thar can be used to create new blocks for the editor
  * xblk2Blk.py transforms the new block into an element of the class "Block", included the skeleton of the C code for the "devices" folder

The folder contains also some utilities that allow to connect the generated code to external plot applications

  * Run in the editor starts the listeners of the TCP/UDP sender blocks, which log the received data to text files in a per-run directory. Double-clicking a Scope Sim block or a TCP/UDP sender block opens the plotter on that block's data file.
  * PlotJugglerInterface.py which sends the data to PlotJuggler (**to be open as external application!**)

PlotJuggler can be simly installed using "snap".

The plot applications allow to save and reload custom configurations (saved as json files).

![image](https://github.com/robertobucher/pysimCoder/assets/8348158/b6fa7074-6e21-451f-bb85-3fac43064f64)
