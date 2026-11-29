// Drives the puzzle netlist like the example test bench, for solve_chip.py:
// one reset cycle, one idle cycle, then 121 cycles with enable = 1 (one input
// bit per cycle), then enable = 0. Only I is left free for the SAT solver.
//
// Yosys "sat" treats every flip-flop as updating once per time step, so one
// step is one clock cycle. cnt starts at 0 (sat -set-init-zero).
module sat_wrapper (input clk, input I, output success, output [7:0] O);
  reg [7:0] cnt;
  always @(posedge clk) if (cnt != 8'd255) cnt <= cnt + 8'd1;
  wire rst_n = cnt >= 8'd1;                     // step 1: reset
  wire enable = cnt >= 8'd2 && cnt <= 8'd122;   // steps 3..123: the 121 bits
  puzzle dut (.clk(clk), .rst_n(rst_n), .enable(enable), .I(I), .O(O), .success(success));
endmodule
