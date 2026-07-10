import 'package:flutter/foundation.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';

class ApiConstants {
  static String get baseUrl {
    // If running on Android emulator, use 10.0.2.2 instead of localhost
    // But since dotenv is used, we prefer the BACKEND_URL from .env
    final envUrl = dotenv.env['BACKEND_URL'];
    if (envUrl != null && envUrl.isNotEmpty) {
      return envUrl;
    }
    if (kReleaseMode) {
      throw Exception('BACKEND_URL is missing from .env in release mode');
    }
    // Default fallback
    return 'http://127.0.0.1:8000';
  }
}
