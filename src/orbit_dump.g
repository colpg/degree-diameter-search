# orbit_dump.g
# dumpactions(G, name, maxindex, dir): for every conjugacy class of subgroups of G of index at most maxindex,
# writes to dir/<name>.act how the generators of G move the right cosets of one subgroup of the class.
# Lines:  G <name> <order> <number of generators>
#         C <class number> <index> <order of the subgroup> <number of conjugates>
#         P <image of coset 0> <image of coset 1> ...      one line for each generator (P 0 for index 1)
# A graph on which G acts with given orbits is then a choice of orbits of G on pairs of cosets: orbit_search.py.
dumpactions := function(G, name, maxindex, dir)
  local gens, cls, c, H, idx, hom, f, k, g, line, p, i;
  gens := SmallGeneratingSet(G);
  cls := ConjugacyClassesSubgroups(G);
  f := OutputTextFile(Concatenation(dir, "/", name, ".act"), false);
  SetPrintFormattingStatus(f, false);
  AppendTo(f, "G ", name, " ", String(Size(G)), " ", String(Length(gens)), "\n");
  k := 0;
  for c in cls do
    H := Representative(c);
    idx := Index(G, H);
    if idx <= maxindex then
      k := k + 1;
      AppendTo(f, "C ", String(k), " ", String(idx), " ", String(Size(H)), " ", String(Size(c)), "\n");
      if idx = 1 then
        for g in gens do AppendTo(f, "P 0\n"); od;
      else
        hom := ActionHomomorphism(G, RightCosets(G, H), OnRight);
        for g in gens do
          p := Image(hom, g);
          line := "P";
          for i in [1..idx] do Append(line, " "); Append(line, String(i^p - 1)); od;
          AppendTo(f, line, "\n");
        od;
      fi;
    fi;
  od;
  CloseStream(f);
  Print(name, " order ", Size(G), ": ", k, " classes of subgroups of index at most ", maxindex, "\n");
end;
