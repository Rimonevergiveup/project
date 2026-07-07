import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/features/feed/match_detail_screen.dart';
import 'package:url_launcher/url_launcher.dart';

final matchesProvider = FutureProvider<List<Map<String, dynamic>>>((ref) async {
  return []; // Mock for now until API is ready
});

class MessagesScreen extends ConsumerWidget {
  const MessagesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final matchesAsync = ref.watch(matchesProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Connections'), centerTitle: true),
      body: matchesAsync.when(
        data: (matches) {
          if (matches.isEmpty) {
            return Center(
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
                      'When AI finds a match between posts, both users will appear here to connect.',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        color: AppColors.textSecondary,
                        fontSize: 14,
                      ),
                    ),
                  ),
                ],
              ),
            );
          }

          return ListView.separated(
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
        error: (err, stack) => Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.cloud_off, size: 48, color: AppColors.textSecondary),
              const SizedBox(height: 12),
              Text(
                'Could not load connections',
                style: TextStyle(color: Colors.grey[600]),
              ),
              const SizedBox(height: 8),
              TextButton.icon(
                onPressed: () => ref.invalidate(matchesProvider),
                icon: const Icon(Icons.refresh),
                label: const Text('Retry'),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMatchTile(BuildContext context, Map<String, dynamic> match) {
    final matchType = match['match_type'] ?? 'person';
    final matchScore = ((match['match_score'] as num?)?.toDouble() ?? 0.0);
    final scorePercent = (matchScore * 100).toInt();
    final status = match['status'] ?? 'pending';
    final otherUser = match['other_user'] as Map<String, dynamic>?;
    final matchedPost = match['matched_post'] as Map<String, dynamic>?;
    final contactShared = match['contact_shared'] == true;

    String title;
    String subtitle;
    IconData icon;
    Color statusColor;

    if (matchType == 'document') {
      title = 'Document Match';
      subtitle = '$scorePercent% match';
      icon = Icons.description;
    } else {
      final postName = matchedPost?['name'] ?? 'Unknown';
      final postType = matchedPost?['type'] ?? '';
      title = postName;
      subtitle = '${postType.toString().toUpperCase()} • $scorePercent% match';
      icon = Icons.person;
    }

    switch (status) {
      case 'confirmed':
        statusColor = AppColors.success;
        break;
      case 'rejected':
        statusColor = AppColors.error;
        break;
      default:
        statusColor = const Color(0xFFF39C12);
    }

    return ListTile(
      leading: Stack(
        children: [
          CircleAvatar(
            backgroundColor: AppColors.primary.withValues(alpha: 0.1),
            child: otherUser != null
                ? Text(
                    (otherUser['fullName'] ?? '?')[0].toUpperCase(),
                    style: const TextStyle(
                      color: AppColors.primary,
                      fontWeight: FontWeight.bold,
                      fontSize: 18,
                    ),
                  )
                : Icon(icon, color: AppColors.primary),
          ),
          Positioned(
            bottom: 0,
            right: 0,
            child: Container(
              width: 14,
              height: 14,
              decoration: BoxDecoration(
                color: statusColor,
                shape: BoxShape.circle,
                border: Border.all(color: Colors.white, width: 2),
              ),
            ),
          ),
        ],
      ),
      title: Text(
        otherUser?['fullName'] ?? title,
        style: const TextStyle(fontWeight: FontWeight.w600),
      ),
      subtitle: Text(
        subtitle,
        style: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
      ),
      trailing: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (contactShared && otherUser?['phoneNumber'] != null)
            IconButton(
              icon: const Icon(Icons.phone, color: AppColors.success, size: 20),
              onPressed: () async {
                final uri = Uri.parse('tel:${otherUser!['phoneNumber']}');
                if (await canLaunchUrl(uri)) {
                  await launchUrl(uri);
                }
              },
            ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: statusColor.withValues(alpha: 0.1),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Text(
              status.toUpperCase(),
              style: TextStyle(
                fontSize: 10,
                fontWeight: FontWeight.bold,
                color: statusColor,
              ),
            ),
          ),
        ],
      ),
      onTap: () {
        Navigator.push(
          context,
          MaterialPageRoute(
            builder: (context) => MatchDetailScreen(
              notificationData: {
                'match_type': matchType,
                'match_score': matchScore,
                'face_similarity': match['face_similarity'],
                'nlp_similarity': match['nlp_similarity'],
                'contact_name': otherUser?['fullName'],
                'contact_phone': otherUser?['phoneNumber'],
                'match_post_id': matchedPost?['id'],
              },
            ),
          ),
        );
      },
    );
  }
}
