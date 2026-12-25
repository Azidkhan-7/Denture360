import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class DccColors {
  static const warmWhite = Color(0xFFFAFAF7);
  static const deepTeal = Color(0xFF155E63);
  static const softEmerald = Color(0xFF3D8B78);
  static const lightMint = Color(0xFFE7F3EF);
  static const charcoal = Color(0xFF253238);
  static const mutedGrey = Color(0xFF5C676B);
  static const softCream = Color(0xFFF4F0E8);
  static const warmBorder = Color(0xFFE4DFD4);
  static const alertAmberBg = Color(0xFFFBF3E4);
  static const alertAmberInk = Color(0xFF8A5A12);
}

ThemeData buildDccTheme({bool largeMode = false}) {
  final baseText = GoogleFonts.manropeTextTheme();
  final scale = largeMode ? 1.14 : 1.0;

  return ThemeData(
    useMaterial3: true,
    scaffoldBackgroundColor: DccColors.warmWhite,
    colorScheme: const ColorScheme.light(
      primary: DccColors.deepTeal,
      onPrimary: Colors.white,
      secondary: DccColors.softEmerald,
      onSecondary: Colors.white,
      surface: Colors.white,
      onSurface: DccColors.charcoal,
      outline: DccColors.warmBorder,
    ),
    textTheme: baseText.copyWith(
      headlineMedium: GoogleFonts.dmSans(
        fontSize: 24 * scale,
        fontWeight: FontWeight.w600,
        color: DccColors.charcoal,
        letterSpacing: -0.4,
      ),
      titleLarge: GoogleFonts.dmSans(
        fontSize: 20 * scale,
        fontWeight: FontWeight.w600,
        color: DccColors.charcoal,
      ),
      titleMedium: TextStyle(
        fontSize: 16 * scale,
        fontWeight: FontWeight.w600,
        color: DccColors.charcoal,
      ),
      bodyLarge: TextStyle(
        fontSize: 16 * scale,
        height: 1.45,
        color: DccColors.charcoal,
      ),
      bodyMedium: TextStyle(
        fontSize: 14 * scale,
        height: 1.45,
        color: DccColors.mutedGrey,
      ),
    ),
    appBarTheme: AppBarTheme(
      backgroundColor: DccColors.warmWhite,
      foregroundColor: DccColors.charcoal,
      elevation: 0,
      scrolledUnderElevation: 0.5,
      titleTextStyle: GoogleFonts.dmSans(
        fontSize: 18 * scale,
        fontWeight: FontWeight.w600,
        color: DccColors.charcoal,
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: DccColors.deepTeal,
        foregroundColor: Colors.white,
        minimumSize: Size(double.infinity, largeMode ? 58 : 52),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        elevation: 0,
        textStyle: TextStyle(fontSize: 15 * scale, fontWeight: FontWeight.w600),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: DccColors.deepTeal,
        side: const BorderSide(color: DccColors.warmBorder),
        minimumSize: Size(0, largeMode ? 54 : 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: DccColors.warmBorder),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: DccColors.warmBorder),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: DccColors.deepTeal, width: 1.8),
      ),
    ),
    cardTheme: CardTheme(
      color: Colors.white,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: DccColors.warmBorder),
      ),
    ),
  );
}
