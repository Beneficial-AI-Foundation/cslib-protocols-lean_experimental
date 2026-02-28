-- ===============================
-- One-Time Pad OTP) Formalization
-- ===============================

variable {n : Nat}

-- ==================================================================
-- Cryptography elements
-- ==================================================================

-- This part would live in a Lean file under Algorithms/Cryptography

section crypto

-- A message/key/ciphertext is a vector of bits of length n
def Bits (n) := Fin n → Bool

-- XOR on bits
def xorBits {n} (a b : Bits n) : Bits n :=
  fun i => xor (a i) (b i)

-- XOR is its own inverse
theorem xorBits_cancel (a b : Bits n) : xorBits (xorBits a b) b = a := by
  funext i; simp [xorBits]

theorem xorBits_left_cancel (a b : Bits n) : xorBits a (xorBits a b) = b := by
  funext i; simp [xorBits]

end crypto

-- ==================================================================
-- OTP formalization
-- ==================================================================

-- The following name space would live under
--                          Systems/Distributed/Protocol

namespace OTP

-- Encryption: c = m XOR k
def encrypt (m k : Bits n) : Bits n := xorBits m k

-- Decryption: m = c XOR k (same operation)
def decrypt (c k : Bits n) : Bits n := xorBits c k

-- ==================================================================
-- Correctness: decrypt(encrypt(m, k), k) = m
-- ==================================================================

theorem correctness (m k : Bits n) :
    decrypt (encrypt m k) k = m :=
  xorBits_cancel m k

-- ==================================================================
-- Perfect Secrecy (Shannon)
-- For any message m and ciphertext c, there exists a unique
-- key k such that encrypt(m, k) = c
-- ==================================================================

theorem unique_key (m c : Bits n) :
    ∃ k : Bits n, encrypt m k = c ∧ ∀ k' : Bits n,
      encrypt m k' = c → k' = k := by
  refine ⟨xorBits m c, xorBits_left_cancel m c, ?_⟩
  intro k' hk'
  unfold encrypt at hk'
  have h := (xorBits_left_cancel m k').symm
  rwa [hk'] at h

-- ============================================================
-- Corollary: every ciphertext is consistent with every message
-- (for an appropriate key) — this is perfect secrecy
-- ============================================================

theorem perfect_secrecy (m₁ c : Bits n) :
    ∃ k : Bits n, encrypt m₁ k = c :=
  ⟨xorBits m₁ c, xorBits_left_cancel m₁ c⟩

end OTP
