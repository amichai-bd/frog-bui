module positional_ports (
    input  logic value,
    output logic result
);
    fixture_child u_fixture_child (value, result);
endmodule
