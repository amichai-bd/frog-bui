module shortened_instance (
    input  logic value,
    output logic result
);
    fixture_child u_child (
        .value  (value),
        .result (result)
    );
endmodule
