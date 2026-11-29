# 09 Formal verification: scale, other uses, and compilers

[`flow/03-synthesis.md`](flow/03-synthesis.md) proves that a warm-up
netlist is equivalent to its source: it builds a **miter**, unrolls it over
clock cycles, and proves with a SAT solver by **induction** that the
outputs never differ. This doc asks three questions about that method:

1. How large a circuit, and how many cycles, can it handle?
2. What else can it do?
3. Can it check a compiler?

## 1. Scale

The worst case of SAT grows exponentially with the size of the problem,
but real circuits are far from the worst case. What matters most is how
**similar** the two circuits are, and how much **state** they have. The
figures below are orders of magnitude, not exact limits.

| Kind of check | Practical scale | Why |
|---|---|---|
| Combinational (no flip-flops, or flip-flops already matched) | millions of gates | The two circuits are usually similar. The tool finds internal points that are equal in both, merges them, and the rest of the problem gets smaller ("SAT sweeping"). |
| Sequential with **key points** (Synopsys Formality, Cadence Conformal) | full chip blocks, millions of gates | The tool matches the flip-flops of the two designs. Then each check covers only the logic between matched flip-flops: many small combinational problems. |
| Full sequential, like the warm-up miter | thousands to tens of thousands of flip-flops, when the induction converges | The solver reasons about states, not only about logic. |

Some circuits are hard at any size:

- **Multipliers.** Miters of two different multiplier designs are very
  hard for SAT, even for small bit widths. Tools use computer algebra for
  them ([Kaufmann, Biere, Kauers, FMCAD 2019][mult]).
- **Retiming** moves flip-flops through the logic, so the key points do
  not match.
- **Re-encoded state machines** use different bit patterns for the same
  states, so the flip-flops do not match one to one.

## 2. Cycles: bounded and unbounded proofs

There are two kinds of proof, with different limits.

**Bounded model checking (BMC)** is the base case alone. The solver unrolls
k cycles from the start state and searches for a failure. Each cycle adds
one copy of the circuit, so the problem grows linearly with k. Typical
depths are tens to hundreds of cycles for medium designs. BMC is good at
**finding** bugs, but it proves only "no failure in the first k cycles".

**Induction** gives a proof for all cycles, when its step case succeeds.
The warm-up proof needed a window of k = 9 cycles, and about 18,000 SAT
variables. The step case can need a very long window. For example, take a
32-bit counter that must never reach some value. The solver can start the
step case just below that value, so plain k-induction needs a window of
about 2^32 cycles. Two methods fix this:

- **Invariants:** extra facts that you add, for example "the two counters
  are always equal". With the invariant, the step case can succeed at
  k = 1.
- **IC3 / PDR** (property directed reachability) finds such invariants
  automatically, without long unrolling. It is the strongest general
  method today. [ABC][abc] implements it as `pdr`, and
  [SymbiYosys][sby] can run it as the `abc pdr` engine.

## 3. Other uses of the same method

Replace the XOR of the miter with another signal, and the same solver
answers other questions:

| Use | The signal that the solver must keep at 0, or make 1 |
|---|---|
| Equivalence checking | the XOR of the outputs of two designs |
| Property checking | an assertion, for example "the FIFO never overflows" |
| Checking a late fix (ECO) | the XOR of the old and patched netlists, outside the intended change |
| C model vs RTL | the XOR of a hardware datapath and its C reference model |
| Test generation | a signal that a test must reach |

### An example: make `S` = 1 in the warm-up

Ask the solver for an input sequence that makes the output `S` of
`00_source.v` equal to 1:

```
sat -tempinduct -prove S 0 -set-init-zero -seq 1 -maxsteps 20 -show-inputs adder_demo
```

"Prove that `S` is always 0" fails, and the failure is the answer. The
solver found this sequence at depth 9, the shortest possible, because 8
shifts are needed to fill a register:

| Cycle | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | register |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|---|
| `A` | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | `11110001` = 241 |
| `B` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | `11111111` = 255 |

241 + 255 = 496, so `S` = 1 in cycle 9.

**For the puzzle**, this is a real method. With the recovered netlist, ask
for an input sequence that makes `success` = 1. A puzzle can be designed to
resist it, for example with a hash-like function, which is very hard for
SAT. But BMC shows quickly whether a direct search works.

## 4. Compilers: translation validation

A compiler pass rewrites a program, and the rewrite must not change what
the program does. **Translation validation** checks each run of the
compiler: for this input program and this output program, prove that the
output is correct. It does not prove the compiler correct for all inputs.
The idea comes from Pnueli, Siegel and Singerman (TACAS 1998), and Necula
applied it to an optimizing C compiler (PLDI 2000).

The parts map directly from hardware:

| Hardware | Compiler |
|---|---|
| gold design / gate design | the function before / after the pass |
| miter | a formula: "the two functions give different results for the same inputs" |
| SAT on gates | **SMT**: SAT plus theories for bit-vectors, arrays and memory |
| key-point matching | matching the variables and memory states of the two programs (a "simulation relation") |
| k-induction, invariants | loop invariants |
| counterexample input sequence | counterexample function arguments |

### Example: common subexpression elimination (CSE)

CSE finds two computations of the same value and keeps one:

```llvm
; before                                  ; after
define i32 @f(i32 %a, i32 %b) {           define i32 @f(i32 %a, i32 %b) {
  %x = add i32 %a, %b                       %x = add i32 %a, %b
  %y = add i32 %a, %b                       %r = mul i32 %x, %x
  %r = mul i32 %x, %y                       ret i32 %r
  ret i32 %r                              }
}
```

The SMT query is: "are there 32-bit values `a` and `b` for which
`(a+b)*(a+b)` differs from `(a+b)*(a+b)`?". The solver answers "no" at
once. Passes such as CSE keep almost all of the structure, which is the
easy case, as in hardware.

### Undefined behaviour: refinement, not equivalence

In LLVM, `add nsw` means "signed overflow is undefined". The compiler may
then assume that it does not happen:

```llvm
; before                                  ; after
%c = add nsw i32 %x, 1                    ; (nothing)
%r = icmp sgt i32 %c, %x                  ; %r = true
```

The two functions are **not** equivalent: for `%x` = 2^31 - 1, the source
overflows, and the target says `true`. But the source has no defined result
for that input, so any result is allowed. The check is **refinement**: "for
each input, the target does only things that the source allows". Without
`nsw`, the same rewrite is wrong: `x + 1` wraps to -2^31, the comparison is
`false`, and the solver gives `%x` = 2^31 - 1 as the counterexample.
Hardware equivalence has nothing like this, because a gate always has a
defined output.

### Tools

| Tool | What it does |
|---|---|
| [Alive][alive] (PLDI 2015) | proves LLVM peephole rewrite **rules** once, for all inputs. Of more than 300 InstCombine rules translated into it, eight were wrong. |
| [Alive2][alive2] (PLDI 2021) | translation validation for LLVM IR functions, with the Z3 SMT solver. It unrolls loops a fixed number of times, so it is bounded, like BMC. Run over LLVM's unit tests, it found 47 new bugs. It runs in [Compiler Explorer](https://alive2.llvm.org/ce/). |
| [CompCert](https://compcert.org/) | a C compiler with a machine-checked proof (in Coq) that every pass is correct. No solver runs per compilation, but the proof took years of work. |
| Csmith (PLDI 2011) | not a proof: it generates random C programs and compares the results of different compilers (differential testing). It found hundreds of bugs in GCC and LLVM. |

### What makes compilers harder than circuits

1. **Loops.** A loop is like a circuit with state. A bounded check unrolls
   it, and a full proof needs loop invariants.
2. **Memory and pointers.** "Can `p` and `q` point to the same place?"
   makes the formulas large.
3. **Undefined behaviour** needs refinement, not equivalence.
4. **Floating point** is supported by SMT solvers, but slowly.
5. **Size.** Single functions are practical. Whole programs, with all
   their calls, usually are not.

## Things to try

- Run Alive2 in Compiler Explorer on the two examples above.
- Run the warm-up miter with SymbiYosys and the `abc pdr` engine, and
  compare it with `sat -tempinduct`.
- After the netlist recovery, run BMC for `success` = 1 on the puzzle.

[mult]: https://research.jku.at/en/publications/verifying-large-multipliers-by-combining-sat-and-computer-algebra/
[abc]: https://github.com/berkeley-abc/abc
[sby]: https://yosyshq.readthedocs.io/projects/sby/en/latest/
[alive]: https://users.cs.utah.edu/~regehr/papers/pldi15.pdf
[alive2]: https://www-old.cs.utah.edu/~regehr/alive2-pldi21.pdf
