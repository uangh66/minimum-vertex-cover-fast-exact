import os
import sys
sys.setrecursionlimit(10000)


def _greedy_alpha(adj, n):
    """Greedy independent set, low-degree vertices first (adj is sorted
    by decreasing degree).  A lower bound on the optimum."""
    picked = 0
    best = 0
    for v in range(n - 1, -1, -1):
        if not (picked >> v) & 1:
            best += 1
            picked |= adj[v] | (1 << v)
    return best


def _alpha_sparse(adj, n):
    """Maximum independent set by branching on a vertex of maximum
    degree, bounded by a greedy clique cover of the vertices left.
    Strong on sparse graphs, where vertices of degree <= 1 are taken
    for free."""
    best = _greedy_alpha(adj, n)

    def search(mask, cur):
        nonlocal best
        while mask:
            # Bound: partition the remaining vertices into cliques
            # (a greedy colouring of the complement graph).  An
            # independent set takes at most one vertex per clique.
            limit = best - cur
            colours = 0
            rest = mask
            while rest:
                colours += 1
                if colours > limit:
                    break
                avail = rest
                while avail:
                    bit = avail & -avail
                    v = bit.bit_length() - 1
                    rest ^= bit
                    avail &= adj[v]
            if colours <= limit:
                return
            max_v = -1
            max_d = -1
            m = mask
            while m:
                bit = m & -m
                v = bit.bit_length() - 1
                m ^= bit
                d = (adj[v] & mask).bit_count()
                if d <= 1:
                    mask &= ~(adj[v] | bit)
                    cur += 1
                    if cur > best:
                        best = cur
                    break
                if d > max_d:
                    max_d = d
                    max_v = v
            else:
                bit = 1 << max_v
                # Leave max_v out, then take it.
                search(mask ^ bit, cur)
                mask &= ~(adj[max_v] | bit)
                cur += 1
                if cur > best:
                    best = cur
                continue
            continue
        if cur > best:
            best = cur

    search((1 << n) - 1, 0)
    return best


def _alpha_dense(adj, n):
    """Maximum independent set as a maximum clique of the complement
    graph, by branch and bound with a greedy colouring bound
    (colour classes of the complement are cliques here, so the
    candidates that can share a colour are neighbours in adj)."""
    full = (1 << n) - 1
    comp = [full ^ adj[v] ^ (1 << v) for v in range(n)]
    best = _greedy_alpha(adj, n)

    def expand(size, mask):
        nonlocal best
        if size + mask.bit_count() <= best:
            return
        ordered = []
        classes = []
        rest = mask
        while rest:
            avail = rest
            cnt = 0
            while avail:
                bit = avail & -avail
                v = bit.bit_length() - 1
                ordered.append(v)
                cnt += 1
                rest ^= bit
                avail &= adj[v]
            classes.append(cnt)
        cand = mask
        idx = len(ordered)
        for ci in range(len(classes) - 1, -1, -1):
            if size + ci + 1 <= best:
                return
            for _ in range(classes[ci]):
                idx -= 1
                v = ordered[idx]
                cand ^= 1 << v
                new_mask = cand & comp[v]
                if new_mask:
                    if size + 1 + new_mask.bit_count() > best:
                        expand(size + 1, new_mask)
                elif size + 1 > best:
                    best = size + 1

    expand(0, full)
    return best


def alpha_general(adj, n):
    """Size of a maximum independent set; adj[v] is a neighbour bitmask,
    vertices ordered by decreasing degree.  Sparse graphs with uneven
    degrees suit the clique-cover search; denser or regular graphs suit
    the colouring search on the complement."""
    degrees = [a.bit_count() for a in adj]
    deg = sum(degrees) / n
    if deg < 3.5:
        return _alpha_sparse(adj, n)
    if deg < 9:
        var = sum((d - deg) * (d - deg) for d in degrees) / n
        if var > 1.5:
            return _alpha_sparse(adj, n)
    return _alpha_dense(adj, n)


def max_matching(adj, left, n):
    """Maximum bipartite matching size (Kuhn's algorithm)."""
    match_r = [-1] * n
    seen = [0] * n
    stamp = 0

    def augment(u):
        nbrs = adj[u]
        while nbrs:
            bit = nbrs & -nbrs
            v = bit.bit_length() - 1
            nbrs ^= bit
            if seen[v] == stamp:
                continue
            seen[v] = stamp
            if match_r[v] < 0 or augment(match_r[v]):
                match_r[v] = u
                return True
        return False

    total = 0
    for u in sorted(left, key=lambda v: adj[v].bit_count()):
        stamp += 1
        if augment(u):
            total += 1
    return total


def cover_size(n, adj):
    """Exact minimum vertex cover size of one graph."""
    remaining = 0
    for v in range(n):
        if adj[v]:
            remaining |= 1 << v
    colour = [-1] * n
    answer = 0
    while remaining:
        # One connected component, 2-coloured on the way.
        start = (remaining & -remaining).bit_length() - 1
        comp = []
        colour[start] = 0
        stack = [start]
        remaining ^= 1 << start
        bipartite = True
        while stack:
            v = stack.pop()
            comp.append(v)
            m = adj[v]
            while m:
                bit = m & -m
                u = bit.bit_length() - 1
                m ^= bit
                if colour[u] < 0:
                    colour[u] = colour[v] ^ 1
                    remaining &= ~bit
                    stack.append(u)
                elif colour[u] == colour[v]:
                    bipartite = False
        size = len(comp)
        if size == 1:
            continue
        if bipartite:
            left = [v for v in comp if colour[v] == 0]
            answer += max_matching(adj, left, n)
            continue
        # Relabel the component by decreasing degree.
        comp.sort(key=lambda v: -adj[v].bit_count())
        index = [-1] * n
        for i, v in enumerate(comp):
            index[v] = i
        sub = [0] * size
        for i, v in enumerate(comp):
            mask = 0
            m = adj[v]
            while m:
                bit = m & -m
                u = bit.bit_length() - 1
                m ^= bit
                j = index[u]
                if j >= 0:
                    mask |= 1 << j
            sub[i] = mask
        answer += size - alpha_general(sub, size)
    return answer


def solve(data):
    nums = list(map(int, data.split()))
    if not nums:
        return b""
    pos = 1
    out = []
    for _ in range(nums[0]):
        n = nums[pos]
        m = nums[pos + 1]
        pos += 2
        adj = [0] * n
        for _ in range(m):
            u = nums[pos]
            v = nums[pos + 1]
            pos += 2
            if u != v:
                adj[u] |= 1 << v
                adj[v] |= 1 << u
        out.append(str(cover_size(n, adj)))
    return ("\n".join(out) + "\n").encode()


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = [name for name in os.listdir(in_dir) if name.endswith(".in")]
    except OSError:
        names = []
    if names:
        for name in sorted(names):
            with open(os.path.join(in_dir, name), "rb") as fh:
                result = solve(fh.read())
            with open(os.path.join(out_dir, name[:-3] + ".out"), "wb") as fh:
                fh.write(result)
    else:
        sys.stdout.buffer.write(solve(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
