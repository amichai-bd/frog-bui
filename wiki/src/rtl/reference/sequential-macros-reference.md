# Sequential Macro Reference Hint

Purpose: show the expected common sequential/assertion macro vocabulary for issues #9, #11, and later RTL implementation work.

Use this to keep ordinary state flops consistent. The BKM should still document exceptions for memories, CDC, vendor primitives, reset synchronizers, and truly special sequential logic.

```systemverilog
// File: src/rtl/common/macros.svh
// Project: FROG common RTL
// Maintainer: FROG maintainers
// Header Added: 2026-05-05
// Description: Shared SystemVerilog macro definitions.
// Responsibilities: Own reusable DFF, reset, enable, and memory-register macros.
// Spec: wiki/src/rtl/common/SPEC_common_rtl.md; wiki/src/rtl/rtl-coding-style.md

`ifndef FROG_MACROS_SVH
`define FROG_MACROS_SVH

// -----------------------------------------------------------------------------
// Core DFF Definitions
// -----------------------------------------------------------------------------

// Basic D-Flip Flop (Q <= D on posedge CLK)
`define DFF(Q, D, CLK) \
    always_ff @(posedge CLK) begin \
        Q <= D; \
    end

// D-Flip Flop with Reset (Q <= 0 on RST, else Q <= D)
`define DFF_RST(Q, D, CLK, RST) \
    always_ff @(posedge CLK) begin \
        if (RST) Q <= '0; \
        else     Q <= D; \
    end

// D-Flip Flop with Reset to a specific value
`define DFF_RST_VAL(Q, D, CLK, RST, RESET_VAL) \
    always_ff @(posedge CLK) begin \
        if (RST) Q <= RESET_VAL; \
        else     Q <= D; \
    end

// D-Flip Flop with Clock Enable (Q <= D only if EN is active)
`define DFF_EN(Q, D, CLK, EN) \
    always_ff @(posedge CLK) begin \
        if (EN) Q <= D; \
    end

// DFF with both Reset and Enable
`define DFF_RST_EN(Q, D, CLK, EN, RST, RESET_VAL) \
    always_ff @(posedge CLK) begin \
        if (RST) Q <= RESET_VAL; \
        else if (EN) Q <= D; \
    end

// -----------------------------------------------------------------------------
// Memory Macros
// -----------------------------------------------------------------------------

// Macro for memory array DFF with Write Enable.
`define DFF_MEM(MEM, NEXT_MEM, CLK, EN) \
    always_ff @(posedge CLK) begin \
        if (EN) begin \
            for (int i = 0; i < $size(MEM); i++) begin \
                MEM[i] <= NEXT_MEM[i]; \
            end \
        end \
    end

// Macro for memory array DFF with Reset and Write Enable.
`define DFF_MEM_RST(MEM, NEXT_MEM, CLK, RST, EN) \
    always_ff @(posedge CLK) begin \
        if (RST) begin \
            for (int i = 0; i < $size(MEM); i++) begin \
                MEM[i] <= '0; \
            end \
        end else if (EN) begin \
            for (int i = 0; i < $size(MEM); i++) begin \
                MEM[i] <= NEXT_MEM[i]; \
            end \
        end \
    end

// -----------------------------------------------------------------------------
// Assertion Macros
// -----------------------------------------------------------------------------

`ifndef FROG_DISABLE_ASSERTIONS

`define FROG_ASSERT(NAME, CLK, RST, EXPR) \
    NAME: assert property (@(posedge CLK) disable iff (RST) (EXPR)) \
        else $error("FROG_ASSERT %m.%s failed", `"NAME`");

`define FROG_ASSERT_NO_RST(NAME, CLK, EXPR) \
    NAME: assert property (@(posedge CLK) (EXPR)) \
        else $error("FROG_ASSERT %m.%s failed", `"NAME`");

`define FROG_ASSERT_NEVER(NAME, CLK, RST, EXPR) \
    `FROG_ASSERT(NAME, CLK, RST, !(EXPR))

`define FROG_ASSERT_KNOWN(NAME, CLK, RST, SIG) \
    `FROG_ASSERT(NAME, CLK, RST, !$isunknown(SIG))

`define FROG_ASSERT_STABLE_WHEN(NAME, CLK, RST, HOLD, SIG) \
    `FROG_ASSERT(NAME, CLK, RST, (HOLD) |-> $stable(SIG))

`else

`define FROG_ASSERT(NAME, CLK, RST, EXPR)
`define FROG_ASSERT_NO_RST(NAME, CLK, EXPR)
`define FROG_ASSERT_NEVER(NAME, CLK, RST, EXPR)
`define FROG_ASSERT_KNOWN(NAME, CLK, RST, SIG)
`define FROG_ASSERT_STABLE_WHEN(NAME, CLK, RST, HOLD, SIG)

`endif

`endif // FROG_MACROS_SVH
```
