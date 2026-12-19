# Laws in the kernel

Checkout and world spawn are instance facts in `world_studio.laws`.

**Checkout.** A seat stores `capacity`, `occupied`, `exclusive`, and `can_dwell` on its instance state. An exclusive seat allows one holder. A capped seat allows that many. Occupancy is the fact; vox and viz only dress it.

**World spawn.** `spawn_by_rule` places a new instance on a pinned seat, or on a free seat marked `can_dwell`. If `required_pack` is set in world meta, those vens must already exist.

**Dreaming** is not in the kernel. Idle vens stay unwritten until a narrative push fills a nearby open slot. The paper is [`adm/dreaming.md`](../../adm/dreaming.md).
