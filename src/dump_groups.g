# dump_groups.g
# dumpids(n, ids, dir): writes the multiplication table of SmallGroup(n, i) for each i in ids to
# dir/g<n>_<i>.txt (first line: the order; then the table, identity first) and prints one line for each.
dumpids := function(n, ids, dir)
  local i, G, els, e, pos, a, b, f, name, line;
  for i in ids do
    G := SmallGroup(n, i);
    els := ShallowCopy(Elements(G));
    e := One(G);
    pos := Position(els, e);
    els[pos] := els[1]; els[1] := e;
    name := Concatenation(dir, "/g", String(n), "_", String(i), ".txt");
    f := OutputTextFile(name, false);
    SetPrintFormattingStatus(f, false);
    AppendTo(f, String(n), "\n");
    for a in els do
      line := "";
      for b in els do
        Append(line, String(Position(els, a*b) - 1)); Append(line, " ");
      od;
      AppendTo(f, line, "\n");
    od;
    CloseStream(f);
    if n <= 100 then
      Print("g", n, "_", i, " ", StructureDescription(G), " abelian=", IsAbelian(G), "\n");
    else
      Print("g", n, "_", i, " SmallGroup(", n, ",", i, ") abelian=", IsAbelian(G), "\n");
    fi;
  od;
end;
dump := function(n, dir) dumpids(n, [1..NumberSmallGroups(n)], dir); end;
