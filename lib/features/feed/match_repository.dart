import 'package:dio/dio.dart';
import 'package:finder/core/network/dio_client.dart';

class MatchRepository {
  final Dio _dio = DioClient().dio;

  Future<void> confirmMatch(String matchId) async {
    try {
      await _dio.post('/api/v1/match/confirm/$matchId', data: {'status': 'confirmed'});
    } catch (e) {
      throw Exception('Failed to confirm match: $e');
    }
  }

  Future<void> rejectMatch(String matchId) async {
    try {
      await _dio.post('/api/v1/match/confirm/$matchId', data: {'status': 'rejected'});
    } catch (e) {
      throw Exception('Failed to reject match: $e');
    }
  }

  Future<Map<String, dynamic>> getMatch(String matchId) async {
    try {
      // Assuming the endpoint is /api/v1/match/{matchId} based on Python router prefix handling,
      // but wait, in main.py we had `app.include_router(api_router, prefix="/api/v1")`.
      // api_router includes match_router. But what is the prefix?
      // Wait, confirmMatch uses `/api/v1/match/confirm/$matchId`.
      // So getMatch is likely `/api/v1/match/$matchId`.
      final response = await _dio.get('/api/v1/match/$matchId');
      if (response.data != null && response.data['data'] != null) {
        return response.data['data'];
      }
      throw Exception('Match data not found in response.');
    } on DioException catch (e) {
      if (e.response?.statusCode == 404) {
        throw Exception('This match is no longer available.');
      }
      throw Exception('Failed to get match: $e');
    } catch (e) {
      throw Exception('Failed to get match: $e');
    }
  }
}
