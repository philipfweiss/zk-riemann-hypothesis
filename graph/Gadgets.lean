/- Kernel-checked truth tables for the gadgets in reduction.py. -/
namespace Coloring

inductive Color where
  | f | t | base
  deriving DecidableEq

open Color

instance {p : Color → Prop} [DecidablePred p] : Decidable (∀ c, p c) :=
  decidable_of_iff (p f ∧ p t ∧ p base) ⟨
    fun ⟨hf, ht, hb⟩ c => by cases c <;> assumption,
    fun h => ⟨h f, h t, h base⟩⟩

instance {p : Color → Prop} [DecidablePred p] : Decidable (∃ c, p c) :=
  decidable_of_iff (p f ∨ p t ∨ p base) ⟨
    fun h => by
      rcases h with hf | ht | hb
      · exact ⟨f, hf⟩
      · exact ⟨t, ht⟩
      · exact ⟨base, hb⟩,
    fun ⟨c, h⟩ => by cases c <;> simp_all⟩

-- These are exactly the five edges added by _GraphBuilder.gate.
abbrev Gate (x y out : Color) :=
  ∃ a b : Color, a ≠ b ∧ a ≠ out ∧ b ≠ out ∧ x ≠ a ∧ y ≠ b

theorem gate_iff : ∀ x y out : Color, Gate x y out ↔ x ≠ y ∨ out = x := by
  decide

def asColor (b : Bool) : Color := if b then t else f

theorem palette_neighbors :
    ∀ x nx : Color, (x ≠ nx ∧ x ≠ base ∧ nx ≠ base) ↔
      (∃ b : Bool, x = asColor b ∧ nx = asColor (!b)) := by decide

theorem empty_clause : ¬ ∃ z : Color, z ≠ f ∧ z ≠ t ∧ z ≠ base := by decide

theorem unit_clause : ∀ x : Bool, asColor x ≠ f ↔ x = true := by decide

theorem binary_clause :
    ∀ x y : Bool, Gate (asColor x) (asColor y) t ↔ (x || y) = true := by decide

theorem ternary_clause :
    ∀ x y z : Bool,
      (∃ mid : Color, Gate (asColor x) (asColor y) mid ∧ Gate mid (asColor z) t) ↔
        (x || y || z) = true := by decide

-- The following theorem composes the gadgets for an arbitrary 3-CNF.
-- The three named colors fix the global palette permutation. Every literal
-- vertex is shared by its references, while auxiliaries are fresh per clause.
inductive Clause (α : Type) where
  | empty | unit (x : α) | binary (x y : α) | ternary (x y z : α)

def Clause.satisfied (c : Clause α) (read : α → Bool) : Bool :=
  match c with
  | .empty => false
  | .unit x => read x
  | .binary x y => read x || read y
  | .ternary x y z => read x || read y || read z

def Clause.colorable (c : Clause α) (read : α → Color) : Prop :=
  match c with
  | .empty => ∃ z : Color, z ≠ f ∧ z ≠ t ∧ z ≠ base
  | .unit x => read x ≠ f
  | .binary x y => Gate (read x) (read y) t
  | .ternary x y z => ∃ m : Color, Gate (read x) (read y) m ∧ Gate m (read z) t

theorem clause_iff (c : Clause α) (read : α → Bool) :
    c.colorable (fun x => asColor (read x)) ↔ c.satisfied read = true := by
  cases c with
  | empty => exact ⟨fun h => False.elim (empty_clause h), fun h => by contradiction⟩
  | unit x => exact unit_clause (read x)
  | binary x y => exact binary_clause (read x) (read y)
  | ternary x y z => exact ternary_clause (read x) (read y) (read z)

abbrev Opposite (x nx : Color) := x ≠ nx ∧ x ≠ base ∧ nx ≠ base

theorem decode_pair :
    ∀ x nx : Color, Opposite x nx →
      x = asColor (decide (x = t)) ∧ nx = asColor (!(decide (x = t))) := by decide

theorem encode_pair : ∀ b : Bool, Opposite (asColor b) (asColor (!b)) := by decide

-- A literal is a pair (variable, polarity); true polarity means positive.
def readBit (assignment : α → Bool) (lit : α × Bool) : Bool :=
  if lit.2 then assignment lit.1 else !(assignment lit.1)

theorem reduction_iff (clauses : List (Clause (α × Bool))) :
    (∃ coloring : α × Bool → Color,
        (∀ v, Opposite (coloring (v, true)) (coloring (v, false))) ∧
        ∀ c ∈ clauses, c.colorable coloring) ↔
    (∃ assignment : α → Bool, ∀ c ∈ clauses, c.satisfied (readBit assignment) = true) := by
  constructor
  · rintro ⟨coloring, pairs, gadgets⟩
    let assignment := fun v => decide (coloring (v, true) = t)
    refine ⟨assignment, ?_⟩
    have decode : coloring = fun lit => asColor (readBit assignment lit) := by
      funext lit
      rcases lit with ⟨v, polarity⟩
      have h := decode_pair _ _ (pairs v)
      cases polarity with
      | false => exact h.2
      | true => exact h.1
    intro c hc
    have valid := gadgets c hc
    rw [decode] at valid
    exact (clause_iff c (readBit assignment)).mp valid
  · rintro ⟨assignment, valid⟩
    refine ⟨fun lit => asColor (readBit assignment lit), ?_, ?_⟩
    · intro v
      exact encode_pair (assignment v)
    · intro c hc
      exact (clause_iff c (readBit assignment)).mpr (valid c hc)

end Coloring
