// CreatorOne c1-rv32i: a small single-cycle RV32I core, written from the
// RISC-V unprivileged spec for teaching and quick simulation on a CPU-only PC.
// Our own code (the SuneQuist reference has no licence, so nothing is copied).
// Implements all RV32I base instructions except FENCE (no-op), CSR and
// privileged ones. ECALL or EBREAK stop the core (halt = 1).
// Memory: one combinational read port for instructions, one for data,
// byte-enable writes. No caches, no pipeline, no interrupts.
module c1_rv32i (
    input  wire        clk,
    input  wire        rst,
    output wire [31:0] imem_addr,
    input  wire [31:0] imem_rdata,
    output wire [31:0] dmem_addr,
    input  wire [31:0] dmem_rdata,
    output wire [31:0] dmem_wdata,
    output wire [3:0]  dmem_wstrb,
    output reg         halt
);
    reg  [31:0] pc;
    reg  [31:0] x [0:31];
    wire [31:0] ins = imem_rdata;
    assign imem_addr = pc;

    wire [6:0] op  = ins[6:0];
    wire [4:0] rd  = ins[11:7];
    wire [2:0] f3  = ins[14:12];
    wire [4:0] rs1 = ins[19:15];
    wire [4:0] rs2 = ins[24:20];
    wire       f7b = ins[30];

    wire [31:0] a = (rs1 == 5'd0) ? 32'd0 : x[rs1];
    wire [31:0] b = (rs2 == 5'd0) ? 32'd0 : x[rs2];

    wire [31:0] imm_i = {{20{ins[31]}}, ins[31:20]};
    wire [31:0] imm_s = {{20{ins[31]}}, ins[31:25], ins[11:7]};
    wire [31:0] imm_b = {{19{ins[31]}}, ins[31], ins[7], ins[30:25], ins[11:8], 1'b0};
    wire [31:0] imm_u = {ins[31:12], 12'd0};
    wire [31:0] imm_j = {{11{ins[31]}}, ins[31], ins[19:12], ins[20], ins[30:21], 1'b0};

    localparam OP_LUI = 7'b0110111, OP_AUIPC = 7'b0010111, OP_JAL = 7'b1101111, OP_JALR = 7'b1100111,
               OP_BR = 7'b1100011, OP_LD = 7'b0000011, OP_ST = 7'b0100011, OP_IMM = 7'b0010011,
               OP_OP = 7'b0110011, OP_FENCE = 7'b0001111, OP_SYS = 7'b1110011;

    // ALU
    wire        is_imm = (op == OP_IMM);
    wire [31:0] src2   = is_imm ? imm_i : b;
    wire [4:0]  sh     = src2[4:0];
    // arithmetic shift kept in its own signed wire: inside a ?: with an unsigned
    // operand Verilog would turn >>> into a logical shift
    wire signed [31:0] a_s = a;
    wire [31:0] sra_v  = a_s >>> sh;
    reg  [31:0] alu;
    always @(*) begin
        case (f3)
            3'b000: alu = (!is_imm && f7b) ? a - src2 : a + src2;
            3'b001: alu = a << sh;
            3'b010: alu = {31'd0, $signed(a) < $signed(src2)};
            3'b011: alu = {31'd0, $signed(a) < $signed(src2)};
            3'b100: alu = a ^ src2;
            3'b101: alu = f7b ? sra_v : (a >> sh);
            3'b110: alu = a | src2;
            default: alu = a & src2;
        endcase
    end

    // branches
    reg take;
    always @(*) begin
        case (f3)
            3'b000: take = (a == b);
            3'b001: take = (a != b);
            3'b100: take = ($signed(a) < $signed(b));
            3'b101: take = ($signed(a) >= $signed(b));
            3'b110: take = (a < b);
            3'b111: take = (a >= b);
            default: take = 1'b0;
        endcase
    end

    // loads and stores
    wire [31:0] ld_addr = a + imm_i;
    wire [31:0] st_addr = a + imm_s;
    assign dmem_addr = (op == OP_ST) ? st_addr : ld_addr;
    wire [1:0]  off = dmem_addr[1:0];
    wire [31:0] word = dmem_rdata >> {off, 3'b000};
    reg  [31:0] ld_val;
    always @(*) begin
        case (f3)
            3'b000: ld_val = {{24{word[7]}}, word[7:0]};
            3'b001: ld_val = {{16{word[15]}}, word[15:0]};
            3'b100: ld_val = {24'd0, word[7:0]};
            3'b101: ld_val = {16'd0, word[15:0]};
            default: ld_val = dmem_rdata;
        endcase
    end
    wire st = (op == OP_ST) && !halt && !rst;
    assign dmem_wdata = b << {off, 3'b000};
    assign dmem_wstrb = !st ? 4'b0000 :
                        (f3 == 3'b000) ? (4'b0001 << off) :
                        (f3 == 3'b001) ? (4'b0011 << off) : 4'b1111;

    // write-back and next pc
    reg        we;
    reg [31:0] wd;
    reg [31:0] npc;
    always @(*) begin
        we = 1'b0; wd = 32'd0; npc = pc + 32'd4;
        case (op)
            OP_LUI:   begin we = 1'b1; wd = imm_u; end
            OP_AUIPC: begin we = 1'b1; wd = pc + imm_u; end
            OP_JAL:   begin we = 1'b1; wd = pc + 32'd4; npc = pc + imm_j; end
            OP_JALR:  begin we = 1'b1; wd = pc + 32'd4; npc = (a + imm_i) & ~32'd1; end
            OP_BR:    begin if (take) npc = pc + imm_b; end
            OP_LD:    begin we = 1'b1; wd = ld_val; end
            OP_IMM, OP_OP: begin we = 1'b1; wd = alu; end
            default: ;
        endcase
    end

    integer i;
    always @(posedge clk) begin
        if (rst) begin
            pc <= 32'd0;
            halt <= 1'b0;
            for (i = 0; i < 32; i = i + 1) x[i] <= 32'd0;
        end else if (!halt) begin
            if (op == OP_SYS) begin
                halt <= 1'b1;
            end else begin
                if (we && rd != 5'd0) x[rd] <= wd;
                pc <= npc;
            end
        end
    end
endmodule
