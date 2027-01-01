/** Owner binding for pick'em entries — pure decision logic (no I/O).
 *
 * Each browser holds a random owner token per sport (localStorage) and
 * sends it with every submit. The server stores only the token's SHA-256
 * hash on the entry (`ownerHash`) and applies this decision on writes:
 *
 * - No existing entry        -> allow; stamp the presented hash (if any).
 * - Entry with a hash        -> allow only when the presented hash matches.
 * - Entry without a hash     -> legacy entry written before owner binding;
 *                               allow, and stamp the presented hash
 *                               (first claim wins).
 */

export type EntryWriteDecision =
  | { allow: true; ownerHash?: string }
  | { allow: false };

export function decideEntryWrite(
  existing: { ownerHash?: string } | null,
  presentedHash: string | null
): EntryWriteDecision {
  if (!existing) {
    return { allow: true, ownerHash: presentedHash ?? undefined };
  }
  if (existing.ownerHash) {
    if (presentedHash && presentedHash === existing.ownerHash) {
      return { allow: true, ownerHash: existing.ownerHash };
    }
    return { allow: false };
  }
  // Legacy entry with no owner yet — first claim wins.
  return { allow: true, ownerHash: presentedHash ?? undefined };
}
