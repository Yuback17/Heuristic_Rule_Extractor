
using System;
using System.Numerics;
using System.Runtime.CompilerServices;
using System.Text;
using Chess.GameLogic;  //remove for external developers


namespace Chess.Contracts
{

    /*
      //-----------------STUBS to include for external developers-------------
     public static class BitBoards
      {
          public const ulong FileA = 0x0101010101010101UL;
          public const ulong FileB = FileA << 1;
          public const ulong FileC = FileA << 2;
          public const ulong FileD = FileA << 3;
          public const ulong FileE = FileA << 4;
          public const ulong FileF = FileA << 5;
          public const ulong FileG = FileA << 6;
          public const ulong FileH = FileA << 7;

          public const ulong Rank1 = 0x00000000000000FFUL;
          public const ulong Rank2 = Rank1 << 8;
          public const ulong Rank3 = Rank1 << 16;
          public const ulong Rank4 = Rank1 << 24;
          public const ulong Rank5 = Rank1 << 32;
          public const ulong Rank6 = Rank1 << 40;
          public const ulong Rank7 = Rank1 << 48;
          public const ulong Rank8 = Rank1 << 56;

          public static readonly ulong[] Files;        // Files[0] = FileA ... Files[7] = FileH
          public static readonly ulong[] Ranks;        // Ranks[0] = Rank1 ... Ranks[7] = Rank8
          public static readonly ulong DarkSquares;    // a1 is dark
          public static readonly ulong LightSquares;
          public static readonly ulong CenterSquares;  // d4, e4, d5, e5  

          public static readonly ulong[,] Between; // squares strictly between a and b when they share a rank, file or diagonal; 0 otherwise (also 0 for neighbors)

          public static readonly ulong[][] PawnAttacks;         // PawnAttacks[isBlack ? 1 : 0][sq] = squares a pawn of that color on sq attacks
          public static readonly ulong[] KnightAttacks;         // [sq]
          public static readonly ulong[] KingAttacks;           // [sq]
          public static readonly ulong[][] PassedPawnMasks;     // [isBlack ? 1 : 0][sq] = same and adjacent files, ranks ahead of sq
          public static readonly ulong[] IsolatedPawnMasks;     // [sq] = adjacent files

          // Attacks from any square for any occupancy; the origin square is not included, blockers are included.
          public static extern ulong GetBishopAttacks(int sq, ulong occupancy);
          public static extern ulong GetRookAttacks(int sq, ulong occupancy);
          public static extern ulong GetQueenAttacks(int sq, ulong occupancy);
      }




      public enum FileState : byte
      {
          /// <summary>Both colors have at least one pawn on the file.</summary>
          Closed = 0,
          /// <summary>White has no pawn on the file but black has at least one (white rooks can use it).</summary>
          SemiOpenForWhite = 1,
          /// <summary>Black has no pawn on the file but white has at least one (black rooks can use it).</summary>
          SemiOpenForBlack = 2,
          /// <summary>Neither color has a pawn on the file.</summary>
          Open = 3
      }

      // --- Supporting Types & Enums ---

      public enum PieceType : byte
      {
          None = 0,
          Pawn = 1,
          Knight = 2,
          Bishop = 3,
          Rook = 4,
          Queen = 5,
          King = 6
      }


      [Flags]
      public enum CastlingRights : byte
      {
          None = 0,
          WhiteKing = 1 << 0, // 1
          WhiteQueen = 1 << 1, // 2
          BlackKing = 1 << 2, // 4
          BlackQueen = 1 << 3,  // 8


          White = WhiteKing | WhiteQueen, // 0011
          Black = BlackKing | BlackQueen, // 1100
          All = White | Black           // 1111
      }





      public struct PieceData
      {

          public ulong attBitboard; //Attack Bitboard for this piece. The origin square is not included, blockers are included.
          public short Value;    //Base Value in centipawns
          public sbyte Square;   //square (0..63) this piece occupies
          public PieceType Type; //current PieceType of this piece
          public sbyte myCsign;  //Sign to apply when computing capture increments (isBlack? 1 : -1) 
          public bool isPawn;    //is this piece a pawn?
          public bool isBlack;   //is this piece of Black color? (true: yes) 
          public byte mobility;  //count of squares available (pseudo-legal)

      }

      public struct ColorBitBoardMaps
      {
          public ulong[] PosMaps;
          public ulong[] AttMaps;
      }

        [Flags]
    public enum PawnStatusFlags : uint
    {
        None = 0,
        Passed = 1 << 0,
        Isolated = 1 << 1,
        Doubled = 1 << 2,
        Backward = 1 << 3,
        CandidatePassed = 1 << 4
    }

    //-----------------END of STUBS to include for external developers-------------
    */




    public interface IBoardQuery
    {
        
        /// <summary>
        /// Squares occupied by the pieces of the given color and type (the board's piece bitboard).
        /// Equivalent to: (isBlack ? ref blackMap : ref whiteMap).PosMaps[(int)type]
        /// </summary>
        ulong GetSquares(bool isBlack, PieceType type);

        /// <summary>
        /// Squares occupied by any piece of the given color.
        /// Equivalent to: (isBlack ? ref blackMap : ref whiteMap).PosMaps[7]
        /// </summary>
        ulong Occupancy(bool isBlack);

        /// <summary>
        /// Squares occupied by any piece of either color.
        /// </summary>
        ulong AllOccupancy { get; }

        /// <summary>
        /// Union of the squares attacked by all pieces of the given color and type (the board's attack bitboard).
        /// Sliders respect blockers. Squares occupied by pieces of either color are included, so a square holding an own piece is a defended squaBitBoards. Pawns attack diagonally only. Pseudo-legal.
        /// Equivalent to: (isBlack ? ref blackMap : ref whiteMap).AttMaps[(int)type]
        /// </summary>
        ulong AttacksBy(bool isBlack, PieceType type);

        /// <summary>
        /// Union of AttacksBy over all piece types of the given color, king included. Pseudo-legal.
        /// Equivalent to:  (isBlack ? ref blackMap : ref whiteMap).AttMaps[7]
        /// </summary>
        ulong AttackMask(bool isBlack);     


        /// <summary>
        ///Returns a mutable reference to the relevant ColorAttackMaps struct.
        ///This struct contains two bitboard arrays: PosMaps[] (storing individual piece position bitboards from indices 1 to 6 and consolidated occupancy at index 7)
        /// and AttMaps[] (storing piece attack masks from indices 1 to 6 and combined color attacks at index 7)
        /// </summary>

        ref ColorBitBoardMaps GetColorMapReference(bool isBlack);


        // ============================================================
        // Piece presence & counts
        // ============================================================

        /// <summary>
        /// Total number of pieces of the given color and type currently on the board.
        /// </summary>
        int PieceCount(bool isBlack, PieceType type);

        /// <summary>
        /// Total number of pieces of the given color and type currently on the board.
        /// </summary>
        /// <remarks>
        /// Performance optimization for situations where colorMap is re-used.
        /// </remarks>
        int PieceCount(ref ColorBitBoardMaps colorMap, PieceType type);

        /// <summary>
        /// What piece occupies the given squaBitBoards. If the square is unoccupied, 
        /// returns a reference to the sentinel empty piece data at index 0.
        /// </summary>
        ref readonly PieceData PieceAt(int square);

        /// <summary>
        /// Index of the piece that occupies the given squaBitBoards. 0 if unoccupied.
        /// Pieces are stored in a PieceData array where index 0 is unused.
        int PieceIndexAt(int square);

        /// <summary>
        /// Sum of standard piece values for the given color, expressed in centipawns
        /// It considers King's base Material = 0
        /// </summary>

        int MaterialValue(bool isBlack);

        /// <summary>
        /// Sum of the base values of the knights, bishops, rooks, and queens of the given color, in centipawns (pawns and king excluded).
        /// Zero means the side has only king and pawns.
        /// </summary>

        int NonPawnMaterial(bool isBlack);

        /// <summary>
        /// Packed signature of the piece counts of both sides (per color and piece type). Equal keys mean equal material.
        /// Used to recognize material combinations and to index endgame knowledge tables.
        long MaterialKey();

        /// <summary>
        /// True if neither side can force mate by any sequence of legal moves, judged from material alone (for example king against king, or king and one minor piece against king).
        /// </summary>

        bool HasInsufficientMaterial();



        /// <summary>
        /// Number of knights and bishops of the given color that no longer stand on their starting squares.
        /// </summary>

        int DevelopedMinors(bool isBlack);


        // ============================================================
        // Attack / mobility
        // ============================================================



        /// Returns the minimum material value of any enemy piece attacking the specified square 
        /// (Least Valuable Attacker / LVA), where the enemy color is determined by enemyIsBlack

        int LeastValuableAttackerValue(int square, bool enemyIsBlack);

        /// <summary>
        /// Returns a bitboard of squares that a piece at the given square can reach, 
        /// filtered to include only squares not attacked by the enemy.
        /// </summary>
        ulong GetSafeDestinationSquares(int pieceSquare);

        /// <summary>
        /// Squares attacked by the piece at square (blockers respected for sliding pieces).
        /// Returns 0 if the square has no piece.
        /// Pseudo-legal
        /// </summary>
        ulong SquaresAttackedFrom(int square);

        /// <summary>
        /// Squares holding a piece of color=isBlack that attacks the given target squaBitBoards.
        /// Core primitive for king safety, Static Exchange Evaluation, and outposts.

        ulong GetAttackersToSquare(ref ColorBitBoardMaps map, int square, bool isBlack);

        /// <summary>
        /// Squares holding a piece of color=isBlack that attacks the given target squaBitBoards.
        /// Core primitive for king safety, Static Exchange Evaluation, and outposts.
        /// </summary>
        ulong GetAttackersToSquare(int square, bool isBlack);

        /// <summary>
        /// Like GetAttackersToSquare, but also includes sliders of color=isBlack lined up behind another attacking slider of the same color (batteries).
        /// </summary>CenterSquares
        /// <remarks>
        /// Performance optimization for hot loops where the color is invariant.
        /// </remarks>

        ulong SquaresAttackedByXRay(ref ColorBitBoardMaps map, int square, bool isBlack);

        ulong SquaresAttackedByXRay(int square, bool isBlack);


        /// <summary>
        /// Shortcut boolean over GetAttackersToSquare - true if at least one piece of Color=isBlack
        /// attacks the given squaBitBoards.
        /// </summary>
        bool IsSquareAttacked(int square, bool isBlack);


        /// <summary>
        /// Shortcut boolean over GetAttackersToSquare - true if at least one piece of Color=isBlack
        /// attacks the given squaBitBoards.
        /// </summary>
        /// // <remarks>
        /// Performance optimization for hot loops where the color is invariant.
        /// </remarks>
        bool IsSquareAttacked(ref ColorBitBoardMaps map, int square);


        /// <summary>
        /// Number of squares a piece on this square can move to (pseudo-legal)
        /// Returns -1 if the square is empty
        int MobilityCount(int square);

        /// <summary>
        /// Aggregate mobility across all pieces of the given color and type
        /// </summary>
        int MobilityCount(bool isBlack, PieceType type);

        /// <summary>
        /// Aggregate mobility across all pieces of the given color and type, excluding squares attacked by enemy pawns.
        /// Pseudo-legal.
        /// </summary>
        int SafeMobilityCount(bool isBlack, PieceType type);


        /// <summary>
        /// Base value (PieceData.Value) of the cheapest piece of color=isBlack that attacks the squaBitBoards.
        /// Returns 0 if no piece of that color attacks it. Pseudo-legal.
        /// </summary>
        int LowestAttackerValue(int square, bool isBlack);

        /// <summary>
        /// Static exchange evaluation of capturing on toSquare with the piece on fromSquare, in centipawns from the capturer's point of view.
        /// Exposes the engine's existing SEE to heuristics.
        /// </summary>
        int StaticExchange(int fromSquare, int toSquare);
     

        /// <summary>
        /// Number of enemy pieces attacked by a piece of color=isBlack that has a lower base value.
        /// </summary>
        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        int ThreatCount(bool isBlack);


        /// <summary>
        /// Number of pseudo-legal moves of color=isBlack whose destination square is not attacked by an enemy piece of lower base value.
        /// Leverages pre-maintained per-piece AttMaps for maximum performance.
        /// </summary>
        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        int SafeMoveCount(bool isBlack);

        /// <summary>
        /// Squares of the non-pawn, non-king pieces of color=isBlack that no piece of the same color defends. Pseudo-legal.
        /// </summary>

        ulong UndefendedPieces(bool isBlack);

        /// <summary>
        /// Squares of the pieces of color=isBlack that are the sole defender of two or more own pieces that an enemy piece attacks.
        /// </summary>
        ulong OverloadedDefenders(bool isBlack);

        // ============================================================
        // Pawn structure
        // ============================================================




        /// <summary>
        /// Returns the Status of the Pawn at square, according to PawnStatusFlags definition.
        /// Merges several functions into one to avoid overlaps in computations. If more than one
        /// single status functions is required, using this combined status function is preferred
        /// </summary>
        PawnStatusFlags GetPawnStatus(int square);



        /// <summary>
        /// True if the pawn on this square has no opposing pawns able to block or
        /// capture it on its way to promotion (same file or adjacent files, ahead
        /// of it from its own perspective). Assumes a pawn is actually on this squaBitBoards.
        /// </summary>
        bool IsPassedPawn(int square);

        /// <summary>
        /// True if the pawn on this square has no friendly pawns on adjacent files.
        /// </summary>

        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        bool IsIsolatedPawn(int square);

        /// <summary>
        /// True if there is more than one friendly pawn on this square's file.
        /// </summary>
        bool IsDoubledPawn(int square);

        /// <summary>
        /// True if the pawn on this square has no friendly pawn on an adjacent file on the same rank or behind it 
        /// (so none can ever protect it) and its stop square is attacked by an enemy pawn.
        /// Assumes a pawn is actually on this squaBitBoards.
        /// </summary>

        bool IsBackwardPawn(int square);


        /// <summary>
        /// Overload to use if piece color is already known (saves lookup to _board[] and pieces)
        /// </summary>
        bool IsBackwardPawn(int square, bool isBlack);


        /// <summary>
        /// True if the pawn on this square is not passed but has at least as many friendly pawns 
        /// able to support its advance (adjacent files, same rank or behind) as enemy pawns able to stop it.
        /// Assumes a pawn is actually on this squaBitBoards.
        /// </summary>

        bool IsCandidatePassedPawn(int square);

        /// <summary>
        /// Count of pawns of the given color on the given file (0=a-file .. 7=h-file).
        /// </summary>
        int PawnsOnFile(int file, bool isBlack);

        /// <summary>
        /// State of the file (0=a-file .. 7=h-file) with respect to pawns of both colors: Closed, SemiOpenForWhite, SemiOpenForBlack, or Open.
        /// Replaces two PawnsOnFile calls.
        /// </summary>


        FileState FileOpenness(int file);

        /// <summary>
        /// Number of pawns of color=isBlack standing on squares of the given square color.
        /// color: 0 = dark squares (a1 is dark), 1 = light squares. Square color is ((sq & 7) + (sq >> 3)) & 1.
        /// </summary>
        int PawnsOnSquareColor(bool isBlack, int color);

        /// <summary>
        /// Returns a read-only span over the pre-allocated pawn chains for the specified color, 
        /// filtered to contain only the active chains.
        /// </summary>

        ReadOnlySpan<ulong> GetPawnChains(bool isBlack);


        /// <summary>
        /// ulong representing the contiguous chain of friendly pawns that includes the pawn on this square, if any.
        /// Returns 0 if the square is empty, not a pawn, or not part of a chain.
        /// </summary>
        ulong PawnChainAt(int square);

        /// <summary>
        /// Square of the rearmost pawn (the base) of the given chain.
        /// </summary>
        int ChainBaseSquare(ulong chain, bool isBlack);

        /// <summary>
        /// Squares holding an enemy pawn that a pawn of color=isBlack attacks (pawn levers available to that side).
        /// </summary>

        ulong PawnTensionSquares(bool isBlack);

        /// <summary>
        /// True if a pawn of color=isBlack can still protect the square: some friendly pawn 
        /// on an adjacent file stands on a rank behind the square and could advance to attack it.
        /// </summary>
        bool CanBeCoveredByPawn(int square, bool isBlack);

        /// <summary>
        /// Squares in the own half of color=isBlack (relative ranks 3 to 5) that none of its pawns can ever cover.
        /// </summary>
        ulong Holes(bool isBlack);

        /// <summary>
        /// Squares of the pawns of color=isBlack whose stop square (directly ahead) is occupied by any piece.
        /// </summary>
        ulong BlockedPawns(bool isBlack);

        /// <summary>
        /// Number of pawn pairs of opposite colors that block each other head-on (facing pawns on adjacent ranks of the same file), for the whole board.
        /// </summary>
        int LockedPawnPairs();


        // ============================================================
        // King safety
        // ============================================================

        /// <summary>
        /// Square currently occupied by the given color's king.
        /// </summary>
        /// <remarks>

        int KingSquare(bool isBlack);

        /// <summary>
        /// True if the given color has castled during the game. Cannot be inferred from the king square and castling rights alone.
        /// </summary>
        /// <remarks>
        /// Tracked incrementally during active game moves. When loading an arbitrary FEN position, 
        /// default to false as historical castling execution cannot be inferred from FEN state alone.
        /// </remarks>
        bool HasCastled(bool isBlack);

        /// <summary>
        /// Count of squares inside the king's 3x3 area that are attacked by any enemy piece. 
        /// Provides a lightweight measure of enemy control and pressure around the king.
        /// </summary>
        int KingZoneAttackedSquaresCount(bool kingIsBlack);

        /// <summary>
        /// Count of unique enemy pieces attacking squares in the king's 3x3 area.
        /// </summary>
        int KingZoneAttackers(bool kingIsBlack);

        /// <summary>
        /// Count of shielding pawns still present in their starting relative position.
        /// </summary>

        int PawnShieldIntegrity(bool isBlack);

        /// <summary>
        /// True if the two kings stand on opposite wings (one on files a to d, the other on files e to h).
        /// </summary>
        bool KingsOnOppositeWings();

        /// <summary>
        /// Squares of the pawns of color=isBlack that stand on the king's file and the two adjacent files, up to two ranks ahead of the king.
        /// Unlike PawnShieldIntegrity, it includes pawns that have left their starting relative position.
        /// </summary>
        ulong ShieldPawnSquares(bool isBlack);

        /// <summary>
        /// Sum of piece-type weights of the unique enemy pieces that attack at least one square of the 3x3 zone around the king of color=isBlack.
        /// Unlike KingZoneAttackers, each piece is counted once and weighted by type. Weights are engine-configurable.
        /// </summary>
        int KingZoneAttackWeight(bool isBlack);


        /// <summary>
        /// Number of squares adjacent to the king of color=isBlack that are not occupied by its own pieces and not attacked by the enemy. Pseudo-legal.
        /// </summary>
        int KingEscapeSquares(bool isBlack);


        /// <summary>
        /// Number of checks available to the opponent against the king of color=isBlack from squares that the pieces of color=isBlack do not attack.
        /// Pseudo-legal.
        /// </summary>
        int SafeChecks(bool isBlack);

        /// <summary>
        /// Squares of the pieces of color=isBlack pinned to their own king by an enemy slider (absolute pins).
        /// </summary>

        ulong PinnedPieces(bool isBlack);

        // ============================================================
        // Positional / control
        // ============================================================

        /// <summary>
        /// Shortcut/alias for IsSquareAttacked, framed for positional-control
        /// heuristics (e.g. "does White control e5"). Semantically identical -
        /// kept separate for readability at call sites if desired.
        /// </summary>
        bool ControlsSquare(int square, bool isBlack);

        /// <summary>
        /// True if the square cannot be challenged by an enemy pawn (no enemy pawn
        /// on an adjacent file can advance to attack it) and is currently defended
        /// by a friendly pawn.
        /// </summary>

        bool IsOutpost(int square, bool isBlack);

        /// <summary>
        /// Aggregate control of the center squares (d4, d5, e4, e5) by the given color. 
        /// Count of ControlsSquare() over the relevant central squares.
        /// </summary>
        int CenterControl(bool isBlack);

        /// <summary>
        /// Net number of squares in the enemy half of the board that color=isBlack controls and the opponent does not.
        /// </summary>
        int SpaceCount(bool isBlack);

        /// <summary>
        /// Squares of the backward pawns of color=isBlack (IsBackwardPawn is true for each).
        /// </summary>
        ulong BackwardPawns(bool isBlack);

        /// <summary>
        /// Squares of strategic importance for color=isBlack: outposts (IsOutpost), 
        /// squares in front of enemy backward pawns, and open-file entry squares on the enemy seventh and eighth ranks.
        /// </summary>

        ulong KeySquares(bool isBlack);

        // ============================================================
        // Game state
        // ============================================================


        bool BlackToMove { get; }


        CastlingRights Castling { get; }


        int EnPassantSquare { get; }


        int HalfmoveClock { get; }

        /// <summary>
        /// Move counter of the game, starting at 1 and increasing after each black move.
        /// HalfmoveClock cannot replace it: it resets on captures and pawn moves.
        /// </summary>
        int FullmoveNumber { get; }

        /// <summary>
        /// Hash key of the current position (probably already on Board for the transposition table). Used for opening book lookups.
        /// </summary>
        ulong PositionKey { get; }

        /// <summary>
        /// True if the given color has at least one fully legal move (king safety checked).
        /// Needed for stalemate detection, since all other queries are pseudo-legal.
        /// </summary>
        bool HasLegalMove(bool isBlack);

        /// <summary>
        /// Game phase measure from 0 (bare endgame) to 256 (all pieces on the board), computed from the remaining non-pawn material.
        /// The scale is a suggestion and can be changed.
        /// </summary>
        int GamePhase { get; }

        /// <summary>
        /// Measure of how open the position is: fewer pawns and more open files give a higher value.
        /// Suggested range 0 to 100.
        /// </summary>
        int Openness();

        /// <summary>
        /// Return true if the king of the color to move NEXT is in check
        /// </summary>
        bool InCheck { get; }


    }
}

