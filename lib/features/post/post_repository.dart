import 'dart:typed_data';
import 'package:dio/dio.dart';
import 'package:finder/core/network/dio_client.dart';
import 'package:http_parser/http_parser.dart';

class PostRepository {
  final Dio _dio = DioClient().dio;

  Future<List<Map<String, dynamic>>> getLostReports({int page = 1, int limit = 20}) async {
    try {
      final response = await _dio.get('/api/v1/lost/', queryParameters: {'page': page, 'limit': limit});
      if (response.data['success']) {
        return List<Map<String, dynamic>>.from(response.data['data']);
      }
      return [];
    } catch (e) {
      throw Exception('Failed to fetch lost reports: $e');
    }
  }

  Future<List<Map<String, dynamic>>> getFoundReports({int page = 1, int limit = 20}) async {
    try {
      final response = await _dio.get('/api/v1/found/', queryParameters: {'page': page, 'limit': limit});
      if (response.data['success']) {
        return List<Map<String, dynamic>>.from(response.data['data']);
      }
      return [];
    } catch (e) {
      throw Exception('Failed to fetch found reports: $e');
    }
  }

  Future<List<Map<String, dynamic>>> getLostDocuments({int page = 1, int limit = 20}) async {
    try {
      final response = await _dio.get('/api/v1/documents/lost', queryParameters: {'page': page, 'limit': limit});
      if (response.data['success']) {
        return List<Map<String, dynamic>>.from(response.data['data']);
      }
      return [];
    } catch (e) {
      throw Exception('Failed to fetch lost documents: $e');
    }
  }

  Future<List<Map<String, dynamic>>> getFoundDocuments({int page = 1, int limit = 20}) async {
    try {
      final response = await _dio.get('/api/v1/documents/found', queryParameters: {'page': page, 'limit': limit});
      if (response.data['success']) {
        return List<Map<String, dynamic>>.from(response.data['data']);
      }
      return [];
    } catch (e) {
      throw Exception('Failed to fetch found documents: $e');
    }
  }


  Future<void> createLostReport({
    required String fullName,
    required int age,
    required String gender,
    required String division,
    required String district,
    required String description,
    String? lastSeenDate,
    String? lastSeenLocation,
    String? contactNumber,
    required Uint8List imageBytes,
    required String filename,
  }) async {
    try {
      FormData formData = FormData.fromMap({
        'full_name': fullName,
        'age': age.toString(),
        'gender': gender,
        'division': division,
        'district': district,
        'description': description,
        'last_seen_date': lastSeenDate ?? '',
        'last_seen_location': lastSeenLocation ?? '',
        'contact_number': contactNumber ?? '',
        'image': MultipartFile.fromBytes(
          imageBytes, 
          filename: filename,
          contentType: MediaType('image', 'jpeg'),
        ),
      });

      // Report creation runs face-embedding inference server-side; the
      // first request after a backend restart can exceed the default 15s
      // receive timeout (model load), which would surface a false failure
      // for a report that was actually created.
      await _dio.post(
        '/api/v1/lost/',
        data: formData,
        options: Options(receiveTimeout: const Duration(seconds: 120)),
      );
    } catch (e) {
      throw Exception('Failed to create lost report: $e');
    }
  }

  Future<void> createFoundReport({
    required String fullName,
    required int age,
    required String gender,
    required String division,
    required String district,
    required String description,
    String? lastSeenDate,
    String? lastSeenLocation,
    String? contactNumber,
    required Uint8List imageBytes,
    required String filename,
  }) async {
    try {
      FormData formData = FormData.fromMap({
        'full_name': fullName,
        'age': age.toString(),
        'gender': gender,
        'division': division,
        'district': district,
        'description': description,
        'last_seen_date': lastSeenDate ?? '',
        'last_seen_location': lastSeenLocation ?? '',
        'contact_number': contactNumber ?? '',
        'image': MultipartFile.fromBytes(
          imageBytes, 
          filename: filename,
          contentType: MediaType('image', 'jpeg'),
        ),
      });

      // See createLostReport: allow time for server-side face embedding.
      await _dio.post(
        '/api/v1/found/',
        data: formData,
        options: Options(receiveTimeout: const Duration(seconds: 120)),
      );
    } catch (e) {
      throw Exception('Failed to create found report: $e');
    }
  }

  Future<void> deleteLostReport(String postId) async {
    try {
      await _dio.delete('/api/v1/lost/$postId');
    } catch (e) {
      throw Exception('Failed to delete lost report: $e');
    }
  }

  Future<void> deleteFoundReport(String postId) async {
    try {
      await _dio.delete('/api/v1/found/$postId');
    } catch (e) {
      throw Exception('Failed to delete found report: $e');
    }
  }

  Future<void> createLostDocument({
    required String docType,
    String? ownerName,
    String? docNumber,
    required String location,
    String? date,
    String? phone,
    String? description,
    required Uint8List imageBytes,
    required String filename,
  }) async {
    try {
      FormData formData = FormData.fromMap({
        'doc_type': docType,
        'owner_name': ownerName ?? '',
        'doc_number': docNumber ?? '',
        'location': location,
        'date': date ?? '',
        'phone': phone ?? '',
        'description': description ?? '',
        'image': MultipartFile.fromBytes(
          imageBytes, 
          filename: filename,
          contentType: MediaType('image', 'jpeg'),
        ),
      });

      await _dio.post('/api/v1/documents/lost', data: formData);
    } catch (e) {
      throw Exception('Failed to create lost document report: $e');
    }
  }

  Future<void> createFoundDocument({
    required String docType,
    String? ownerName,
    String? docNumber,
    required String location,
    String? date,
    String? phone,
    String? description,
    required Uint8List imageBytes,
    required String filename,
  }) async {
    try {
      FormData formData = FormData.fromMap({
        'doc_type': docType,
        'owner_name': ownerName ?? '',
        'doc_number': docNumber ?? '',
        'location': location,
        'date': date ?? '',
        'phone': phone ?? '',
        'description': description ?? '',
        'image': MultipartFile.fromBytes(
          imageBytes, 
          filename: filename,
          contentType: MediaType('image', 'jpeg'),
        ),
      });

      await _dio.post('/api/v1/documents/found', data: formData);
    } catch (e) {
      throw Exception('Failed to create found document report: $e');
    }
  }

  Future<void> deleteDocumentReport(String postId) async {
    try {
      await _dio.delete('/api/v1/documents/$postId');
    } catch (e) {
      throw Exception('Failed to delete document report: $e');
    }
  }
}


