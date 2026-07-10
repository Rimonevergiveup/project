import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/features/chat/chat_provider.dart';
import 'package:finder/features/chat/chat_screen.dart';
import 'package:intl/intl.dart';

class MessagesScreen extends ConsumerWidget {
  const MessagesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final chatListAsync = ref.watch(chatListProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Conversations'), centerTitle: true),
      body: RefreshIndicator(
        onRefresh: () async {
          await ref.read(chatListProvider.notifier).refresh();
        },
        child: chatListAsync.when(
          data: (state) {
            final matches = state.conversations;
            if (matches.isEmpty) {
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
                            Icons.connect_without_contact,
                            size: 64,
                            color: AppColors.secondary.withValues(alpha: 0.4),
                          ),
                          const SizedBox(height: 16),
                          const Text(
                            'No connections yet',
                            style: TextStyle(
                              fontSize: 18,
                              fontWeight: FontWeight.w600,
                              color: AppColors.textSecondary,
                            ),
                          ),
                          const SizedBox(height: 8),
                          const Padding(
                            padding: EdgeInsets.symmetric(horizontal: 40),
                            child: Text(
                              'When you confirm an AI match and start a chat, it will appear here.',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                color: AppColors.textSecondary,
                                fontSize: 14,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  )
                ],
              );
            }

            return ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(8),
              itemCount: matches.length,
              separatorBuilder: (context, index) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final match = matches[index];
                return _buildMatchTile(context, match);
              },
            );
          },
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (err, stack) => ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            children: [
              SizedBox(
                height: MediaQuery.of(context).size.height * 0.7,
                child: Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.cloud_off, size: 48, color: AppColors.textSecondary),
                      const SizedBox(height: 12),
                      Text(
                        'Could not load conversations',
                        style: TextStyle(color: Colors.grey[600]),
                      ),
                      const SizedBox(height: 8),
                      TextButton.icon(
                        onPressed: () => ref.read(chatListProvider.notifier).refresh(),
                        icon: const Icon(Icons.refresh),
                        label: const Text('Retry'),
                      ),
                    ],
                  ),
                ),
              )
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMatchTile(BuildContext context, Map<String, dynamic> conversation) {
    final title = conversation['other_user_name'] ?? 'Unknown User';
    final avatar = conversation['other_user_avatar'];
    
    final lastMessageObj = conversation['last_message'];
    String lastMessageText = 'Start chatting...';
    String timeStr = '';
    bool isUnread = false;
    
    if (lastMessageObj != null) {
      if (lastMessageObj['message_type'] == 'IMAGE') {
        lastMessageText = '📷 Photo';
      } else {
        lastMessageText = lastMessageObj['message'] ?? '';
      }
      
      final createdAt = DateTime.tryParse(lastMessageObj['created_at'] ?? '');
      if (createdAt != null) {
        // Localize time display
        timeStr = DateFormat('MMM dd, hh:mm a').format(createdAt.toLocal());
      }
      
      // If we are NOT the sender, and it is NOT read, show unread badge
      // In this state, we don't strictly have our own user_id easily except through auth,
      // but the server can mark it via the getUnreadCount logic. 
      // For now we'll just check if it's read or not.
      // A better way is server-side returning `unread_count` per conversation.
      isUnread = lastMessageObj['is_read'] == false;
    } else {
      final createdAt = DateTime.tryParse(conversation['created_at'] ?? '');
      if (createdAt != null) {
        timeStr = DateFormat('MMM dd, hh:mm a').format(createdAt.toLocal());
      }
    }

    return ListTile(
      leading: CircleAvatar(
        backgroundColor: AppColors.primary.withValues(alpha: 0.1),
        backgroundImage: avatar != null ? NetworkImage(avatar) : null,
        child: avatar == null
            ? Text(
                title[0].toUpperCase(),
                style: const TextStyle(
                  color: AppColors.primary,
                  fontWeight: FontWeight.bold,
                  fontSize: 18,
                ),
              )
            : null,
      ),
      title: Text(
        title,
        style: TextStyle(fontWeight: isUnread ? FontWeight.bold : FontWeight.w600),
      ),
      subtitle: Text(
        lastMessageText,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          color: isUnread ? AppColors.textPrimary : AppColors.textSecondary, 
          fontSize: 13,
          fontWeight: isUnread ? FontWeight.bold : FontWeight.normal,
        ),
      ),
      trailing: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          if (timeStr.isNotEmpty)
            Text(timeStr, style: const TextStyle(fontSize: 11, color: AppColors.textSecondary)),
          if (isUnread) ...[
            const SizedBox(height: 4),
            Container(
              width: 10,
              height: 10,
              decoration: const BoxDecoration(
                color: AppColors.primary,
                shape: BoxShape.circle,
              ),
            ),
          ]
        ],
      ),
      onTap: () {
        Navigator.push(
          context,
          MaterialPageRoute(
            builder: (context) => ChatScreen(
              conversationId: conversation['id'],
              otherUserName: title,
              otherUserAvatar: avatar,
            ),
          ),
        );
      },
    );
  }
}
