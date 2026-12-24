// Testbench for c1_rv32i: loads program.hex (32-bit words), runs until the
// core halts or MAX_CYCLES, then writes the 32 registers and the data
// signature (words 0x1000..0x10FC) to result.txt. Works with Icarus and Verilator.
`timescale 1ns/1ps
module tb;
    reg clk = 0, rst = 1;
    reg [31:0] mem [0:4095];         // 16 KB, word addressed
    wire [31:0] ia, da, dw; wire [3:0] ws; wire halt;
    c1_rv32i cpu(.clk(clk), .rst(rst), .imem_addr(ia), .imem_rdata(mem[ia[13:2]]),
                 .dmem_addr(da), .dmem_rdata(mem[da[13:2]]), .dmem_wdata(dw), .dmem_wstrb(ws), .halt(halt));
    integer i, cyc, f;
    reg [1023:0] prog;
    always @(posedge clk) begin
        if (ws[0]) mem[da[13:2]][7:0]   <= dw[7:0];
        if (ws[1]) mem[da[13:2]][15:8]  <= dw[15:8];
        if (ws[2]) mem[da[13:2]][23:16] <= dw[23:16];
        if (ws[3]) mem[da[13:2]][31:24] <= dw[31:24];
    end
    initial begin
        for (i = 0; i < 4096; i = i + 1) mem[i] = 32'd0;
        if (!$value$plusargs("prog=%s", prog)) prog = "program.hex";
        $readmemh(prog, mem);
        #1 clk = 1; #1 clk = 0;   // one clock with reset held (reset is synchronous)
        #1 rst = 0;
        for (cyc = 0; cyc < 200000 && !halt; cyc = cyc + 1) begin
            #1 clk = 1; #1 clk = 0;
        end
        f = $fopen("result.txt", "w");
        $fwrite(f, "cycles %0d halted %0d\n", cyc, halt);
        for (i = 0; i < 32; i = i + 1) $fwrite(f, "x%0d %08x\n", i, (i == 0) ? 32'd0 : cpu.x[i]);
        for (i = 0; i < 64; i = i + 1) $fwrite(f, "m%0d %08x\n", i, mem[1024 + i]);
        $fclose(f);
        $finish;
    end
endmodule
