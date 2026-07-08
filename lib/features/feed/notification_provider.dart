import 'dart:async';
import 'dart:math';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:finder/features/feed/notification_repository.dart';

final notificationRepoProvider = Provider<NotificationRepository>((ref) {
  return NotificationRepository();
});

// A custom class to hold both notifications and unread count
class NotificationState {
  final List<Map<String, dynamic>> notifications;
  final int unreadCount;

  NotificationState({
    required this.notifications,
    required this.unreadCount,
  });

  NotificationState copyWith({
    List<Map<String, dynamic>>? notifications,
    int? unreadCount,
  }) {
    return NotificationState(
      notifications: notifications ?? this.notifications,
      unreadCount: unreadCount ?? this.unreadCount,
    );
  }
}

class NotificationNotifier extends AsyncNotifier<NotificationState> {
  RealtimeChannel? _channel;
  Timer? _reconnectTimer;
  int _reconnectAttempts = 0;
  final _maxReconnectDelay = 30000; // 30 seconds

  @override
  Future<NotificationState> build() async {
    ref.onDispose(() {
      _cleanupRealtime();
    });

    _setupRealtime();
    return _fetchData();
  }

  Future<NotificationState> _fetchData() async {
    final repo = ref.read(notificationRepoProvider);
    final notifications = await repo.getNotifications(limit: 100);
    final unreadCount = await repo.getUnreadCount();
    return NotificationState(
      notifications: notifications,
      unreadCount: unreadCount,
    );
  }

  void _setupRealtime() {
    _cleanupRealtime();

    try {
      final supabase = Supabase.instance.client;
      final userId = supabase.auth.currentUser?.id;

      if (userId == null) return;

      _channel = supabase.channel('public:notifications');
      
      _channel!.onPostgresChanges(
        event: PostgresChangeEvent.all,
        schema: 'public',
        table: 'notifications',
        filter: PostgresChangeFilter(
          type: PostgresChangeFilterType.eq,
          column: 'user_id',
          value: userId,
        ),
        callback: (payload) {
          debugPrint('Realtime notification update received: ${payload.eventType}');
          _refreshData();
        },
      ).subscribe((status, [error]) {
        if (status == RealtimeSubscribeStatus.closed || 
            status == RealtimeSubscribeStatus.channelError) {
          _scheduleReconnect();
        } else if (status == RealtimeSubscribeStatus.subscribed) {
          debugPrint('Successfully subscribed to notifications realtime');
          _reconnectAttempts = 0;
        }
      });
    } catch (e) {
      debugPrint('Error setting up realtime notifications: $e');
      _scheduleReconnect();
    }
  }

  void _scheduleReconnect() {
    _reconnectTimer?.cancel();
    
    // Exponential backoff: 1s, 2s, 4s, 8s, 16s, max 30s
    final delay = min(1000 * pow(2, _reconnectAttempts).toInt(), _maxReconnectDelay);
    _reconnectAttempts++;
    
    debugPrint('Scheduling realtime reconnect in $delay ms (Attempt $_reconnectAttempts)');
    
    _reconnectTimer = Timer(Duration(milliseconds: delay), () {
      _setupRealtime();
    });
  }

  void _cleanupRealtime() {
    _reconnectTimer?.cancel();
    if (_channel != null) {
      Supabase.instance.client.removeChannel(_channel!);
      _channel = null;
    }
  }

  Future<void> _refreshData() async {
    try {
      final newState = await _fetchData();
      state = AsyncValue.data(newState);
    } catch (e) {
      debugPrint('Error refreshing notifications: $e');
    }
  }

  Future<void> refresh() async {
    state = const AsyncValue.loading();
    try {
      final newState = await _fetchData();
      state = AsyncValue.data(newState);
    } catch (e, st) {
      state = AsyncValue.error(e, st);
    }
  }

  Future<void> markAsRead(String notificationId) async {
    try {
      await ref.read(notificationRepoProvider).markAsRead(notificationId);
      await _refreshData(); // Optimistic update could be added here
    } catch (e) {
      debugPrint('Failed to mark as read: $e');
    }
  }

  Future<void> markAllAsRead() async {
    try {
      await ref.read(notificationRepoProvider).markAllAsRead();
      await _refreshData();
    } catch (e) {
      debugPrint('Failed to mark all as read: $e');
    }
  }
}

final notificationProvider = AsyncNotifierProvider<NotificationNotifier, NotificationState>(() {
  return NotificationNotifier();
});
