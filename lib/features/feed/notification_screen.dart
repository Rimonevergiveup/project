import 'package:flutter/material.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/features/auth/auth_controller.dart';
import 'package:finder/features/feed/match_detail_screen.dart';
import 'package:intl/intl.dart';

final notificationsProvider = StreamProvider<List<Map<String, dynamic>>>((ref) {
  final user = ref.watch(authControllerProvider).value;
  if (user == null) return Stream.value([]);

  return Supabase.instance.client
      .from('notifications')
      .stream(primaryKey: ['id'])
      .eq('user_id', user.id)
      .order('createdAt', ascending: false)
      .map((snapshot) => snapshot.toList());
});

// Unread count provider
final unreadCountProvider = Provider<int>((ref) {
  final notifications = ref.watch(notificationsProvider).value ?? [];
  return notifications.where((n) => n['is_read'] != true).length;
});

class NotificationScreen extends ConsumerWidget {
  const NotificationScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final notificationsAsync = ref.watch(notificationsProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
        actions: [
          TextButton(
            onPressed: () => _markAllAsRead(ref),
            child: const Text('Mark all read'),
          ),
        ],
      ),
      body: notificationsAsync.when(
        data: (notifications) {
          if (notifications.isEmpty) {
            return Center(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(
                    Icons.notifications_off_outlined,
                    size: 60,
                    color: AppColors.secondary.withValues(alpha: 0.5),
                  ),
                  const SizedBox(height: 16),
                  const Text(
                    'No notifications yet',
                    style: TextStyle(
                      color: AppColors.textSecondary,
                      fontSize: 16,
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'You\'ll be notified when AI finds a match',
                    style: TextStyle(
                      color: AppColors.textSecondary,
                      fontSize: 13,
                    ),
                  ),
                ],
              ),
            );
          }
          return ListView.separated(
            itemCount: notifications.length,
            separatorBuilder: (_, __) => const Divider(height: 1),
            itemBuilder: (context, index) {
              final notification = notifications[index];
              return _buildNotificationTile(context, ref, notification);
            },
          );
        },
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, stack) => Center(child: Text('Error: $err')),
      ),
    );
  }

  Widget _buildNotificationTile(
    BuildContext context,
    WidgetRef ref,
    Map<String, dynamic> notification,
  ) {
    final createdAt = notification['createdAt'];
    DateTime? date;
    if (createdAt is String) {
      date = DateTime.tryParse(createdAt);
    }
    final timeStr = date != null
        ? DateFormat('MMM dd, hh:mm a').format(date)
        : 'Just now';

    final isRead = notification['is_read'] == true;
    final data = notification['data'] as Map<String, dynamic>?;
    final notifType = data?['type'] ?? '';
    final isMatch = notifType == 'match_found' || notifType == 'document_match';
    final isConfirmed = notifType == 'match_confirmed';
    final isRejected = notifType == 'match_rejected';
    final isContactShared = notifType == 'contact_shared';

    // Choose icon and color based on type
    IconData icon;
    Color iconColor;
    if (isMatch) {
      icon = data?['match_type'] == 'document'
          ? Icons.description
          : Icons.face_retouching_natural;
      iconColor = const Color(0xFFF39C12);
    } else if (isConfirmed) {
      icon = Icons.check_circle;
      iconColor = AppColors.success;
    } else if (isRejected) {
      icon = Icons.cancel;
      iconColor = AppColors.error;
    } else if (isContactShared) {
      icon = Icons.phone_in_talk;
      iconColor = AppColors.primary;
    } else {
      icon = Icons.notifications;
      iconColor = AppColors.primary;
    }

    // Match score badge
    final matchScore = data?['match_score'] as num?;
    final scorePercent = matchScore != null ? (matchScore * 100).toInt() : null;

    return Container(
      color: isRead ? null : AppColors.primary.withValues(alpha: 0.03),
      child: ListTile(
        leading: Stack(
          children: [
            CircleAvatar(
              backgroundColor: iconColor.withValues(alpha: 0.1),
              child: Icon(icon, color: iconColor),
            ),
            if (!isRead)
              Positioned(
                right: 0,
                top: 0,
                child: Container(
                  width: 10,
                  height: 10,
                  decoration: const BoxDecoration(
                    color: AppColors.primary,
                    shape: BoxShape.circle,
                  ),
                ),
              ),
          ],
        ),
        title: Text(
          notification['title'] ?? 'Notification',
          style: TextStyle(
            fontWeight: isRead ? FontWeight.normal : FontWeight.bold,
          ),
        ),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              notification['body'] ?? '',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 6),
            Row(
              children: [
                Text(
                  timeStr,
                  style: const TextStyle(
                    fontSize: 12,
                    color: AppColors.textSecondary,
                  ),
                ),
                if (scorePercent != null) ...[
                  const SizedBox(width: 8),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                    decoration: BoxDecoration(
                      color: _getScoreColor(scorePercent).withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Text(
                      '$scorePercent% match',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.bold,
                        color: _getScoreColor(scorePercent),
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ],
        ),
        isThreeLine: true,
        trailing: isMatch
            ? const Icon(Icons.chevron_right, color: AppColors.secondary)
            : null,
        onTap: () {
          // Mark as read
          _markAsRead(notification['id']);

          // Navigate to match details if applicable
          if (data != null && (isMatch || isConfirmed || isContactShared)) {
            Navigator.push(
              context,
              MaterialPageRoute(
                builder: (context) => MatchDetailScreen(notificationData: data),
              ),
            );
          }
        },
      ),
    );
  }

  Color _getScoreColor(int percent) {
    if (percent >= 80) return const Color(0xFF27AE60);
    if (percent >= 60) return const Color(0xFFF39C12);
    if (percent >= 40) return const Color(0xFFE67E22);
    return AppColors.error;
  }

  void _markAsRead(String notificationId) {
    try {
      Supabase.instance.client
          .from('notifications')
          .update({'is_read': true})
          .eq('id', notificationId)
          .then((_) {});
    } catch (e) {
      debugPrint('Failed to mark as read: $e');
    }
  }

  void _markAllAsRead(WidgetRef ref) {
    final user = ref.read(authControllerProvider).value;
    if (user == null) return;

    try {
      Supabase.instance.client
          .from('notifications')
          .update({'is_read': true})
          .eq('user_id', user.id)
          .eq('is_read', false)
          .then((_) {});
    } catch (e) {
      debugPrint('Failed to mark all as read: $e');
    }
  }
}
