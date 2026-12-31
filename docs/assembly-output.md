# Assembly output

Humble compiles straight down to commented, human-readable x86-64
GAS assembly. `cc` assembles and links it. There is no virtual
machine, no garbage collector and no interpreter in the output
path. Output is deterministic: same source, same assembly, byte
for byte — which is what will make the stage-2 self-compile proof
checkable.

```sh
./humble compile examples/greet.hum
```

A piece of what comes out:

```asm
humble_greet:  # to greet(person)
    pushq %rbp
    movq %rsp, %rbp
    subq $16, %rsp  # room for named values
    movq %rdi, -16(%rbp)  # parameter person
    # contract proven at compile time: needs person is not empty
    # give back ...
    leaq .Ltext_0(%rip), %rax
    pushq %rax
    movq -16(%rbp), %rax
    movq %rax, %rsi
    popq %rdi
    call humble_concat  # join two pieces of text
    movq %rax, -8(%rbp)  # this is 'the result'
    # contract proven at compile time: promises the result starts with "Hello"
    movq -8(%rbp), %rax
    jmp .Lgreet_done
```

Every task is a labelled block and comments say what the Humble
lines meant. Checked arithmetic, bounds checks and unproven
contracts are visible in the assembly as explicit checks with
plain messages. Helpers for text, lists and files are hand-written
assembly using only the C library for printing, memory and files.

The assembly is straightforward rather than fast, by design:
readability first. An optimiser that never sacrifices readable
output by default is on the [roadmap](roadmap.md).
