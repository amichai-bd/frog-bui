// FROG common RTL macro definitions.
// Owns ordinary sequential-state and assertion macro vocabulary.

`ifndef FROG_MACROS_SVH
`define FROG_MACROS_SVH

`define DFF(Q, D, CLK) \
    always_ff @(posedge CLK) begin \
        Q <= D; \
    end

`define DFF_RST(Q, D, CLK, RST) \
    always_ff @(posedge CLK) begin \
        if (RST) Q <= '0; \
        else     Q <= D; \
    end

`define DFF_RST_VAL(Q, D, CLK, RST, RESET_VAL) \
    always_ff @(posedge CLK) begin \
        if (RST) Q <= RESET_VAL; \
        else     Q <= D; \
    end

`define DFF_EN(Q, D, CLK, EN) \
    always_ff @(posedge CLK) begin \
        if (EN) Q <= D; \
    end

`define DFF_RST_EN(Q, D, CLK, EN, RST, RESET_VAL) \
    always_ff @(posedge CLK) begin \
        if (RST) Q <= RESET_VAL; \
        else if (EN) Q <= D; \
    end

`define DFF_MEM(MEM, NEXT_MEM, CLK, EN) \
    always_ff @(posedge CLK) begin \
        if (EN) begin \
            for (int i = 0; i < $size(MEM); i++) begin \
                MEM[i] <= NEXT_MEM[i]; \
            end \
        end \
    end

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

// HOLD is sampled one cycle earlier because a hold prevents the *next* update.
// Sampling HOLD in the same cycle as $stable would fail on the cycle a hold
// first asserts, when the signal legitimately still carries its new value.
`define FROG_ASSERT_STABLE_WHEN(NAME, CLK, RST, HOLD, SIG) \
    `FROG_ASSERT(NAME, CLK, RST, $past(HOLD) |-> $stable(SIG))

`else

`define FROG_ASSERT(NAME, CLK, RST, EXPR)
`define FROG_ASSERT_NO_RST(NAME, CLK, EXPR)
`define FROG_ASSERT_NEVER(NAME, CLK, RST, EXPR)
`define FROG_ASSERT_KNOWN(NAME, CLK, RST, SIG)
`define FROG_ASSERT_STABLE_WHEN(NAME, CLK, RST, HOLD, SIG)

`endif

`endif // FROG_MACROS_SVH
