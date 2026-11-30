SetPrintFormattingStatus("*stdout*", false);
Read("src/orbit_dump.g");
aff := function(M, q, n) return Image(IsomorphismPermGroup(SemidirectProduct(M, GF(q)^n))); end;
L := [
 ["A5", AlternatingGroup(5)], ["SL25", SL(2,5)], ["A5xC2", DirectProduct(AlternatingGroup(5), CyclicGroup(IsPermGroup, 2))],
 ["S5xC2", DirectProduct(SymmetricGroup(5), CyclicGroup(IsPermGroup, 2))], ["A5xC3", DirectProduct(AlternatingGroup(5), CyclicGroup(IsPermGroup, 3))],
 ["A5xS3", DirectProduct(AlternatingGroup(5), SymmetricGroup(3))], ["S4xS3", DirectProduct(SymmetricGroup(4), SymmetricGroup(3))],
 ["PSL27", PSL(2,7)], ["PSL27xC2", DirectProduct(PSL(2,7), CyclicGroup(IsPermGroup, 2))], ["SL27", SL(2,7)],
 ["A6", AlternatingGroup(6)], ["S6", SymmetricGroup(6)], ["PGL29", PGL(2,9)], ["PSL28", PSL(2,8)], ["PGammaL28", PGammaL(2,8)],
 ["PSL211", PSL(2,11)], ["PGL211", PGL(2,11)], ["PSL213", PSL(2,13)], ["A7", AlternatingGroup(7)],
 ["AGL17", aff(GL(1,7), 7, 1)], ["AGL18", aff(GL(1,8), 8, 1)], ["AGL19", aff(GL(1,9), 9, 1)], ["AGL111", aff(GL(1,11), 11, 1)],
 ["AGL113", aff(GL(1,13), 13, 1)], ["AGL116", aff(GL(1,16), 16, 1)], ["AGL117", aff(GL(1,17), 17, 1)], ["AGL119", aff(GL(1,19), 19, 1)], ["AGL123", aff(GL(1,23), 23, 1)],
 ["AGL125", aff(GL(1,25), 25, 1)], ["ASL23", aff(SL(2,3), 3, 2)], ["AGL23", aff(GL(2,3), 3, 2)], ["AGL32", aff(GL(3,2), 2, 3)], ["PSU33", PSU(3,3)], ["M11", MathieuGroup(11)],
 ["PSL33", PSL(3,3)], ["PGL27xC2", DirectProduct(PGL(2,7), CyclicGroup(IsPermGroup, 2))], ["S4xS4", DirectProduct(SymmetricGroup(4), SymmetricGroup(4))],
 ["S3wrS2xS3", DirectProduct(WreathProduct(SymmetricGroup(3), SymmetricGroup(2)), SymmetricGroup(3))], ["S5xS3", DirectProduct(SymmetricGroup(5), SymmetricGroup(3))]
];
for x in L do dumpactions(x[2], x[1], 480, "actions"); od;
QUIT;
