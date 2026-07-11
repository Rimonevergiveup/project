import 'package:dio/dio.dart';
import 'package:finder/core/network/dio_client.dart';

class NotificationRepository {
  final Dio _dio = DioClient().dio;

  Future<List<Map<String, dynamic>>> getNotifications({int page = 1, int limit = 20}) async {
    try {
      final response = await _dio.get('/api/v1/notification/', queryParameters: {
        'page': page,
        'limit': limit,
      });
      if (response.data != null && response.data['data'] != null) {
        return List<Map<String, dynamic>>.from(response.data['data']);
      }
      return [];
    } catch (e) {
      throw Exception('Failed to load notifications: $e');
    }
  }

  Future<int> getUnreadCount() async {
    try {
      final response = await _dio.get('/api/v1/notification/unread-count');
      if (response.data != null && response.data['data'] != null) {
        return response.data['data']['count'] ?? 0;
      }
      return 0;
    } catch (e) {
      throw Exception('Failed to get unread count: $e');
    }
  }

  Future<void> markAsRead(String notificationId) async {
    try {
      await _dio.put('/api/v1/notification/$notificationId/read');
    } catch (e) {
      throw Exception('Failed to mark notification as read: $e');
    }
  }

  Future<void> markAllAsRead() async {
    try {
      await _dio.put('/api/v1/notification/read-all');
    } catch (e) {
      throw Exception('Failed to mark all notifications as read: $e');
    }
  }
}
