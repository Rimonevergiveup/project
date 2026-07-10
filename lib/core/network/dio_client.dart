import 'package:dio/dio.dart';
import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:flutter/foundation.dart';
import 'package:finder/core/network/api_constants.dart';

class DioClient {
  static final DioClient _instance = DioClient._internal();
  late final Dio dio;

  factory DioClient() {
    return _instance;
  }

  DioClient._internal() {
    dio = Dio(BaseOptions(
      baseUrl: ApiConstants.baseUrl,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 15),
      headers: {
        'Accept': 'application/json',
      },
    ));

    dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        // Let Dio set the correct Content-Type for FormData (multipart)
        // Only force application/json for non-FormData requests
        if (options.data is! FormData) {
          options.headers['Content-Type'] ??= 'application/json';
        }

        final session = Supabase.instance.client.auth.currentSession;
        if (session != null && session.accessToken.isNotEmpty) {
          debugPrint('DioClient: Attaching token');
          options.headers['Authorization'] = 'Bearer ${session.accessToken}';
        } else {
          debugPrint('DioClient: NO TOKEN AVAILABLE (session is null or empty)');
        }
        return handler.next(options);
      },
      onError: (DioException e, handler) {
        String errorMessage = "Something went wrong";
        
        if (e.response != null && e.response?.data != null) {
          final data = e.response?.data;
          if (data is Map<String, dynamic> && data['error'] != null) {
            final errObj = data['error'];
            if (errObj is Map<String, dynamic> && errObj['message'] != null) {
              errorMessage = errObj['message'];
            }
          } else if (data is Map<String, dynamic> && data['detail'] != null) {
            if (data['detail'] is String) {
              errorMessage = data['detail'];
            } else if (data['detail'] is List) {
              errorMessage = "Validation error: Please check your input.";
            }
          }
        }
        
        // Return a new exception with the custom message so it bubbles up cleanly
        final customError = DioException(
          requestOptions: e.requestOptions,
          response: e.response,
          type: e.type,
          error: errorMessage,
          message: errorMessage,
        );
        
        return handler.next(customError);
      },
    ));
  }
}
