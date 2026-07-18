import 'package:flutter/material.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/features/feed/connect_screen.dart';
import 'package:finder/features/feed/notification_provider.dart';
import 'package:finder/features/feed/match_repository.dart';
import 'package:intl/intl.dart';

final matchRepoProvider = Provider<MatchRepository>((ref) {
  return MatchRepository();
});

class NotificationScreen extends ConsumerWidget {
  const NotificationScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final notificationStateAsync = ref.watch(notificationProvider);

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
      body: RefreshIndicator(
        onRefresh: () async {
          await ref.read(notificationProvider.notifier).refresh();
        },
        child: notificationStateAsync.when(
          data: (state) {
            final notifications = state.notifications;
            if (notifications.isEmpty) {
              return ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                children: [
                  SizedBox(
                    height: MediaQuery.of(context).size.height * 0.7,
                    child: Center(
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
                    ),
                  ),
                ],
              );
            }
            return ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              itemCount: notifications.length,
              separatorBuilder: (context, index) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final notification = notifications[index];
                return _buildNotificationTile(context, ref, notification);
              },
            );
          },
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (err, stack) => Center(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Icon(Icons.error_outline_rounded, size: 48, color: AppColors.error),
                const SizedBox(height: 12),
                Text('Failed to load notifications: $err'),
                const SizedBox(height: 8),
                TextButton(
                  onPressed: () {
                    ref.read(notificationProvider.notifier).refresh();
                  },
                  child: const Text('Try Again'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildNotificationTile(
    BuildContext context,
    WidgetRef ref,
    Map<String, dynamic> notification,
  ) {
    final createdAt = notification['created_at'];
    DateTime? date;
    if (createdAt is String) {
      date = DateTime.tryParse(createdAt);
    }
    final timeStr = date != null
        ? DateFormat('MMM dd, hh:mm a').format(date)
        : 'Just now';

    final isRead = notification['is_read'] == true;
    final data = notification['metadata'] as Map<String, dynamic>? ?? {};
    // Backend field is `notification_type`; keep `type` as a legacy fallback.
    final notifType = notification['notification_type'] ?? notification['type'] ?? '';
    final isMatch = notifType == 'match_found' || notifType == 'document_match';
    final isConfirmed = notifType == 'match_confirmed';
    final isRejected = notifType == 'match_rejected';
    final isContactShared = notifType == 'contact_shared';

    // Choose icon and color based on type
    IconData icon;
    Color iconColor;
    if (isMatch) {
      icon = data['match_type'] == 'document'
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
    final matchScore = data['match_score'] as num?;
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
              notification['message'] ?? '',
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
        onTap: () async {
          // Mark as read immediately for UX
          _markAsRead(ref, notification['id']);

          // Navigate to match details if applicable
          if (data.isNotEmpty && (isMatch || isConfirmed || isContactShared)) {
            final matchId =
                data['match_id'] ?? notification['match_id'] ?? data['id'];
            if (matchId == null) return;
            
            // Show loading indicator
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('Loading match details...'),
                duration: Duration(milliseconds: 500),
              ),
            );

            try {
              // Validate match exists on backend
              await ref.read(matchRepoProvider).getMatch(matchId.toString());
              
              // Validation succeeded, push screen
              final fullMatchData = await ref.read(matchRepoProvider).getMatch(matchId.toString());
              if (context.mounted) {
                ScaffoldMessenger.of(context).hideCurrentSnackBar();
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => ConnectScreen(
                      matchData: fullMatchData,
                      notificationId: notification['id'],
                    ),
                  ),
                );
              }
            } catch (e) {
              if (context.mounted) {
                ScaffoldMessenger.of(context).hideCurrentSnackBar();
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(e.toString().replaceAll('Exception: ', '')),
                    backgroundColor: AppColors.error,
                  ),
                );
              }
            }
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

  Future<void> _markAsRead(WidgetRef ref, String notificationId) async {
    try {
      await ref.read(notificationProvider.notifier).markAsRead(notificationId);
    } catch (e) {
      debugPrint('Failed to mark as read: $e');
    }
  }

  Future<void> _markAllAsRead(WidgetRef ref) async {
    try {
      await ref.read(notificationProvider.notifier).markAllAsRead();
    } catch (e) {
      debugPrint('Failed to mark all as read: $e');
    }
  }
}
