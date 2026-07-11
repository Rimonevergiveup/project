import 'package:finder/core/network/dio_client.dart';

class ChatRepository {
  final DioClient _dioClient;

  ChatRepository() : _dioClient = DioClient();

  Future<Map<String, dynamic>> startChat(String matchId, String notificationId) async {
    final response = await _dioClient.dio.post(
      '/api/v1/chat/start',
      data: {
        'match_id': matchId,
        'notification_id': notificationId,
      },
    );
    return response.data;
  }

  Future<List<Map<String, dynamic>>> getConversations() async {
    final response = await _dioClient.dio.get('/api/v1/chat/conversations');
    final data = response.data['conversations'] as List;
    return List<Map<String, dynamic>>.from(data);
  }

  Future<Map<String, dynamic>> getMessages(String conversationId, {int limit = 50, int offset = 0}) async {
    final response = await _dioClient.dio.get(
      '/api/v1/chat/$conversationId/messages',
      queryParameters: {'limit': limit, 'offset': offset},
    );
    return response.data;
  }

  Future<Map<String, dynamic>> sendMessage(String conversationId, {String messageType = 'TEXT', String? message, String? imageUrl}) async {
    final response = await _dioClient.dio.post(
      '/api/v1/chat/$conversationId/messages',
      data: {
        'message_type': messageType,
        if (message != null) 'message': message,
        if (imageUrl != null) 'image_url': imageUrl,
      },
    );
    return response.data;
  }

  Future<void> markAsRead(String conversationId) async {
    await _dioClient.dio.put('/api/v1/chat/$conversationId/read');
  }

  Future<int> getUnreadCount() async {
    final response = await _dioClient.dio.get('/api/v1/chat/unread-count');
    return response.data['unread_count'] as int;
  }
}
