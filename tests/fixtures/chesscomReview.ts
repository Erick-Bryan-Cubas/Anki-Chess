// Chess.com analysis export (Share > PGN) with its Game Review marks, starting from a FEN
export const reviewPgn = `
[Event "Live Chess"]
[Result "1-0"]
[SetUp "1"]
[FEN "r5k1/3r1ppp/1pp1b3/p7/PqpPPR2/4B3/1PP2QPP/5RK1 w - - 1 21"]

21. c3 Qxa4 $2 {[%c_effect
a4;square;a4;type;Mistake;size;100%25;animated;false;persistent;true]} 22. Qg3
b5 $2 {[%c_effect
b5;square;b5;type;Mistake;size;100%25;animated;false;persistent;true]} 23. d5
cxd5 24. Bd4 $1 {[%c_effect
d4;square;d4;type;GreatFind;size;100%25;animated;false;persistent;true]} 24...
f6 $2 {[%c_effect
f6;square;f6;type;Mistake;size;100%25;animated;false;persistent;true]} (24... g6
{Padrão Estratégico: Complexo de cores} 25. Qh4 b4 $2 {[%c_effect
b4;square;b4;type;Mistake;size;100%25;animated;false;persistent;true]} 26.
Qxh7+ $3 {[%c_effect
h7;square;h7;type;Brilliant;size;100%25;animated;false;persistent;true]} 26...
Kxh7 27. Rh4+ $1 {[%c_effect
h4;square;h4;type;GreatFind;size;100%25;animated;false;persistent;true]} 27...
Kg8 28. Rh8# {Ponto de coincidência}) 25. Rxf6 Re8 $6 {[%c_effect
e8;square;e8;type;Inaccuracy;size;100%25;animated;false;persistent;true]} 26.
exd5 Bxd5 $6 {[%c_effect
d5;square;d5;type;Inaccuracy;size;100%25;animated;false;persistent;true]} 27.
Rd6 (27. Qe5 $3 {[%c_effect
e5;square;e5;type;Brilliant;size;100%25;animated;false;persistent;true]} 27...
Rxe5 $6 {[%c_effect
e5;square;e5;type;Inaccuracy;size;100%25;animated;false;persistent;true]} 28.
Rf8# $1 {[%c_effect
f8;square;f8;type;GreatFind;size;100%25;animated;false;persistent;true]}) 27...
Rxd6 $2 {[%c_effect
d6;square;d6;type;Mistake;size;100%25;animated;false;persistent;true]} 28. Qxg7#
{[%c_effect
g1;square;g1;type;Winner;animated;true,g8;square;g8;type;CheckmateBlack;animated;true]}
1-0
`;
