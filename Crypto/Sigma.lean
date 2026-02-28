import Mathlib.Tactic

universe u v w x y

class SigmaProtocol
    (Statement : Type u) (Witness   : Type v)
    (Commitment: Type w) (Challenge : Type x)
    (Response  : Type y) where
  rel      : Statement → Witness → Prop
  commit   : Statement → Witness → Commitment
  respond  : Statement → Witness → Commitment → Challenge → Response
  verify   : Statement → Commitment → Challenge → Response → Prop
  extract  : Statement → Commitment →
             Challenge → Response →
             Challenge → Response → Witness
  -- Properties that every instance must satisfy
  complete : ∀ (s : Statement) (w : Witness) (e : Challenge),
               rel s w →
               verify s (commit s w) e (respond s w (commit s w) e)
  sound    : ∀ (s : Statement) (a : Commitment) (e e' : Challenge) (z z' : Response),
               e ≠ e' →
               verify s a e z →
               verify s a e' z' →
               rel s (extract s a e z e' z')
  shvzk    : ∃ (simulate : Statement → Challenge → Commitment × Response),
               ∀ (s : Statement) (e : Challenge),
                 let (a, z) := simulate s e
                 verify s a e z

-- Helper lemmas for groups of exponent q
section ExpQ

variable {G : Type u} [CommGroup G] {q : ℕ} [Fact q.Prime]
variable (hG : ∀ x : G, x ^ q = 1)
include hG

omit [Fact q.Prime] in
private lemma pow_mod_eq (y : G) (n : ℕ) : y ^ (n % q) = y ^ n := by
  conv_rhs => rw [(Nat.div_add_mod n q).symm]
  rw [pow_add, pow_mul, hG y, one_pow, one_mul]

omit [Fact q.Prime] in
private lemma pow_val_mul (y : G) (a b : ZMod q) :
    y ^ (a * b).val = (y ^ a.val) ^ b.val := by
  rw [ZMod.val_mul, pow_mod_eq hG, pow_mul]

private lemma pow_val_sub (y : G) (a b : ZMod q) :
    y ^ (a - b).val = y ^ a.val * (y ^ b.val)⁻¹ := by
  have h : y ^ (a - b).val * y ^ b.val = y ^ a.val := by
    rw [← pow_add, ← pow_mod_eq hG y ((a - b).val + b.val)]
    congr 1; rw [← ZMod.val_add, sub_add_cancel]
  exact eq_mul_inv_of_mul_eq h

end ExpQ

-- G is a cyclic group of order q, with q a prime. Since g is a generator, g ^ q = 1.
instance SchnorrProtocol {G : Type u} [CommGroup G] (g : G) (q : ℕ) [Fact q.Prime]
    (hG : ∀ x : G, x ^ q = 1) :
    SigmaProtocol G (ZMod q × ZMod q) G (ZMod q) (ZMod q) where
  rel      := fun x rw => x = g ^ rw.2.val
  commit   := fun _ rw => g ^ rw.1.val
  respond  := fun _ rw _ e => rw.1 + e * rw.2
  verify   := fun x a e z => g ^ z.val = a * x ^ e.val
  extract  := fun _ _ e z e' z' => (0, (z - z') * (e - e')⁻¹)
  complete := by
    intro s w e hrel
    subst hrel
    have hval : (w.1 + e * w.2).val = (w.1.val + e.val * w.2.val) % q := by
      simp [ZMod.val_add, ZMod.val_mul, Nat.add_mod,
          Nat.mod_eq_of_lt (Nat.mod_lt _ (Nat.Prime.pos (Fact.out)))]
    rw [hval, pow_mod_eq hG, pow_add, mul_comm e.val w.2.val, pow_mul]
  sound := by
    intro x a e e' z z' hne hv hv'
    simp only
    have h1 : g ^ z.val * (g ^ z'.val)⁻¹ = x ^ e.val * (x ^ e'.val)⁻¹ := by
      rw [hv, hv']; group
      simp only [ZMod.natCast_val, Int.reduceNeg, zpow_neg, zpow_one, mul_inv_cancel_comm]
    have hdiff : g ^ (z - z').val = x ^ (e - e').val := by
      rw [pow_val_sub hG g z z', pow_val_sub hG x e e', h1]
    calc x
        = x ^ (1 : ZMod q).val := by rw [ZMod.val_one q, pow_one]
      _ = x ^ ((e - e') * (e - e')⁻¹).val := by
            congr 1; congr 1; exact (mul_inv_cancel₀ (sub_ne_zero.mpr hne)).symm
      _ = (x ^ (e - e').val) ^ (e - e')⁻¹.val := pow_val_mul hG x _ _
      _ = (g ^ (z - z').val) ^ (e - e')⁻¹.val := by rw [hdiff]
      _ = g ^ ((z - z') * (e - e')⁻¹).val := (pow_val_mul hG g _ _).symm
  shvzk :=
    ⟨fun x e => (g ^ (0 : ZMod q).val * (x ^ e.val)⁻¹, 0), by
      intro x e; simp only; group⟩
