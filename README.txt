The format for running the python file which converts the memory dump csv to the ramword hex is:

python3 dump2hex.py <csv_file_name> -p <output_file_name>

This generates 2 .hex files named as <output_file_name>_RAM1.hex and <output_file_name>_RAM2.hex.
The first one should be loaded to the left RAM block of the ram_word and the second to the right one.

To run the program itself we should open the Temp subcircuit of the logisim circuit and we should run the clock then click the RESTART pin. Once the RESTART pin is disabled the program will be run and then halted. The output can be found by inspecting ram_word or regfile16 according to what is required.
