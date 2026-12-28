# Manifold 1744 · A 22-triangle intersection and reload test

[Original report](https://github.com/elalish/manifold/issues/1744) · [Correction](https://github.com/elalish/manifold/pull/1789) · [Compact recipe](compact.json) · [Native C++](regression.cpp) · [All disjoint contractions](batches.json)

The two original operands are valid. The reporter's 246-face intermediate file already has forbidden contacts. Start at the intersection, then serialize and reload it. A standalone load of that intermediate would be a different test.

| Input | Left + right faces | Intersection → reload faces | Volume before reload | Volume after reload on 3.4.1 |
|---|---:|---:|---:|---:|
| Original | 100 + 280 | 246 → 240 | 0.035118833293 | 0.035674126408 |
| Default order | 14 + 18 | 38 → 36 | 0.006143325021 | 0.006698622921 |
| Multiple starts | 8 + 14 | 24 → 22 | 0.004559697480 | 0.005114990595 |

The volume increases by about 0.000555293115 in the original and the smallest pair, differing by less than 2 × 10⁻¹⁴. The same two oriented triangle keys witness the change. At the merge of the correction, the count and volume are stable on reload. See [the original measurements](https://github.com/nazeeh111/Solidrift/actions/runs/52251550425/job/161583766755) and [the complete audit](https://github.com/nazeeh111/Solidrift/actions/runs/52300909018/job/161747287605).

## Rebuild the two small meshes

Use a fresh checkout of this repository, Python 3.10 or later, a C++20 compiler and git. Run all commands at the repository root. Use new output directories. No installed Solidrift package is needed.

```sh
mkdir reproduction
curl -fLsS --proto '=https' --proto-redir '=https' --max-filesize 1048576 https://github.com/user-attachments/files/28500262/a.txt -o reproduction/a.txt
curl -fLsS --proto '=https' --proto-redir '=https' --max-filesize 1048576 https://github.com/user-attachments/files/28500263/b.txt -o reproduction/b.txt
python3 examples/issue1744/rebuild.py --compact reproduction/a.txt reproduction/b.txt reproduction/small
```

If GitHub cannot serve the files, use exact local copies. The [standard-library rebuilder](rebuild.py) checks both byte hashes, composes vertex maps and projects original faces once. It requires final indexed geometry digest `54105829bb60e86485fa8b0c886c0fcd37bf3937968d86a2437ffa13f062916c`. Omit `--compact` to rebuild the earlier 32-face result in a different directory. The two original attachments and derived meshes remain under their authors' terms. Keep generated geometry and embedded tests private unless you have permission to share them.

## Run the C++ regression

```sh
git init reproduction/manifold
git -C reproduction/manifold fetch --depth 1 https://github.com/elalish/manifold.git \
  31afd71d17c7a94cfaeada83f657d7b42628ead6 969b1417afdee87dbc6147cf676bc04799418ec2
git -C reproduction/manifold worktree add --detach ../before 31afd71d17c7a94cfaeada83f657d7b42628ead6
git -C reproduction/manifold worktree add --detach ../after 969b1417afdee87dbc6147cf676bc04799418ec2
tools/native/build.sh reproduction/before reproduction/old
tools/native/build.sh reproduction/after reproduction/fixed
c++ -std=c++20 -DMANIFOLD_PAR=-1 -Ireproduction/before/include \
  examples/issue1744/regression.cpp reproduction/old/libmanifold.a -o reproduction/test-old
c++ -std=c++20 -DMANIFOLD_PAR=-1 -Ireproduction/after/include \
  examples/issue1744/regression.cpp reproduction/fixed/libmanifold.a -o reproduction/test-fixed
```

Run these commands separately. The standalone test checks statuses, face counts, the intersection volume and the signed change. Exit 1 indicates the expected gain, exit 0 a stable reload and exit 2 an unexpected result. The full local export below also checks the localized surface changes.

```sh
reproduction/test-old reproduction/small/A.obj reproduction/small/B.obj
reproduction/test-fixed reproduction/small/A.obj reproduction/small/B.obj
```

## Replay and challenge the result

```sh
a=reproduction/a.txt
b=reproduction/b.txt
old=reproduction/old/roundtrip
fixed=reproduction/fixed/roundtrip
python3 -m solidrift reduce roundtrip "$a" "$b" --engine "$old" --control "$fixed" \
  --pairs --replay examples/issue1744/compact.json --out reproduction/replayed
cmp reproduction/small/A.obj reproduction/replayed/A.obj
cmp reproduction/small/B.obj reproduction/replayed/B.obj
python3 -I tools/check_witness.py --compact reproduction/small "$old" "$fixed"
python3 -m tools.check_batches reproduction/small "$old" "$fixed"
```

The emitted `reproduction/replayed/regression.cpp` embeds both reduced OBJ inputs and the two oriented triangle checks. Compile it with the same two commands as above, replacing the source path. That executable needs no files or Python at runtime.

The independent check uses integer separating axes, a separate projection of the input triangles and fresh native calls. All 66 directed singles and 1,628 disjoint pairs fail. The full audit includes those moves and every larger disjoint matching, up to seven edges. Expect 781,070 nonempty matchings, 707,451 invalid and 73,619 losing the signature. This check can take several minutes. An unavailable backend, a changed digest, an incomplete enumeration or a smaller reproducer blocks verification.

## Repeat the search

```sh
python3 -m solidrift reduce roundtrip "$a" "$b" --engine "$old" --control "$fixed" \
  --multistart --pairs --out reproduction/search
cmp reproduction/search/A.obj reproduction/small/A.obj
cmp reproduction/search/B.obj reproduction/small/B.obj
```

Sixteen descents and final pair search used 18,164 proposals in total. The selected path has 67 accepted batches. An earlier default-order path used 2,170 proposals and 72 batches. To repeat the earlier trace, replace the search flags with `--replay examples/issue1744/recipe.json`. A different floating-point build can change proposals or measurements. There is no global optimality claim.

The issue was closed before this work. A [maintainer response](https://github.com/elalish/manifold/issues/1744#issuecomment-8136352413) addressed the separate generated sliver control. It indicated no need for an extra test of the historical defect. No upstream validation of the original-pair reduction is implied.
