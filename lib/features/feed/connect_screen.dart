import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/features/chat/chat_provider.dart';
import 'package:finder/features/chat/chat_screen.dart';

class ConnectScreen extends ConsumerStatefulWidget {
  final Map<String, dynamic> matchData;
  final String notificationId;

  const ConnectScreen({
    super.key,
    required this.matchData,
    required this.notificationId,
  });

  @override
  ConsumerState<ConnectScreen> createState() => _ConnectScreenState();
}

class _ConnectScreenState extends ConsumerState<ConnectScreen> {
  bool _isLoading = false;

  @override
  Widget build(BuildContext context) {
    final status = widget.matchData['status'] as String? ?? 'unknown';
    final similarityScore = widget.matchData['similarity_score'] as num?;
    final scorePercent = similarityScore != null ? (similarityScore * 100).toInt() : 0;
    final matchedFields = widget.matchData['matched_fields'] as Map<String, dynamic>? ?? {};
    final canChat = widget.matchData['can_chat'] == true;

    final lostPost = widget.matchData['lost_post'] as Map<String, dynamic>? ?? {};
    final foundPost = widget.matchData['found_post'] as Map<String, dynamic>? ?? {};
    final lostUser = widget.matchData['lost_user'] as Map<String, dynamic>? ?? {};
    final foundUser = widget.matchData['found_user'] as Map<String, dynamic>? ?? {};

    return Scaffold(
      appBar: AppBar(
        title: const Text('Match Connection'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // 1. Match Summary
            _buildMatchSummary(status, scorePercent),
            const SizedBox(height: 24),

            // 2. Reports Comparison
            const Text(
              'Report Details',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),
            _buildReportCard('Lost Report', lostPost),
            const SizedBox(height: 12),
            _buildReportCard('Found Report', foundPost),
            const SizedBox(height: 24),

            // 3. Matched Fields
            if (matchedFields.isNotEmpty) ...[
              const Text(
                'Matched Fields',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 12),
              _buildMatchedFields(matchedFields),
              const SizedBox(height: 24),
            ],

            // 4. User Information
            const Text(
              'Matched Users',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(child: _buildUserCard('Lost Owner', lostUser)),
                const SizedBox(width: 12),
                Expanded(child: _buildUserCard('Found Owner', foundUser)),
              ],
            ),
            const SizedBox(height: 32),

            // 5. Chat Button
            _isLoading
                ? const Center(child: CircularProgressIndicator())
                : ElevatedButton.icon(
                    onPressed: canChat ? () => _startChat(context) : null,
                    icon: const Icon(Icons.chat_bubble_outline),
                    label: const Text('Start Chat'),
                    style: ElevatedButton.styleFrom(
                      padding: const EdgeInsets.symmetric(vertical: 16),
                      backgroundColor: canChat ? AppColors.primary : Colors.grey,
                      disabledBackgroundColor: Colors.grey.withValues(alpha: 0.5),
                    ),
                  ),
            if (!canChat) ...[
              const SizedBox(height: 8),
              const Text(
                'Chat is disabled because the match is not confirmed or matched.',
                textAlign: TextAlign.center,
                style: TextStyle(color: AppColors.textSecondary, fontSize: 12),
              )
            ],
            const SizedBox(height: 32),
          ],
        ),
      ),
    );
  }

  Widget _buildMatchSummary(String status, int scorePercent) {
    Color statusColor;
    switch (status.toLowerCase()) {
      case 'confirmed':
        statusColor = AppColors.success;
        break;
      case 'matched':
        statusColor = AppColors.primary;
        break;
      case 'rejected':
      case 'expired':
        statusColor = AppColors.error;
        break;
      default:
        statusColor = AppColors.secondary;
    }

    return Card(
      elevation: 0,
      color: statusColor.withValues(alpha: 0.1),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: statusColor.withValues(alpha: 0.3)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Status', style: TextStyle(color: AppColors.textSecondary)),
                const SizedBox(height: 4),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: statusColor,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    status.toUpperCase(),
                    style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 12),
                  ),
                ),
              ],
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                const Text('Similarity', style: TextStyle(color: AppColors.textSecondary)),
                const SizedBox(height: 4),
                Text(
                  '$scorePercent%',
                  style: TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                    color: statusColor,
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildReportCard(String title, Map<String, dynamic> post) {
    final name = post['name'] ?? post['title'] ?? 'Unknown Item';
    final location = post['location'] ?? post['district'] ?? 'Unknown Location';
    final description = post['description'] ?? 'No description provided';

    return Card(
      elevation: 1,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      child: Padding(
        padding: const EdgeInsets.all(12.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.primary)),
            const Divider(),
            Text(name, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
            const SizedBox(height: 4),
            Row(
              children: [
                const Icon(Icons.location_on, size: 14, color: AppColors.textSecondary),
                const SizedBox(width: 4),
                Expanded(child: Text(location, style: const TextStyle(color: AppColors.textSecondary, fontSize: 12))),
              ],
            ),
            const SizedBox(height: 8),
            Text(description, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13)),
          ],
        ),
      ),
    );
  }

  Widget _buildMatchedFields(Map<String, dynamic> matchedFields) {
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: matchedFields.entries.map((e) {
        final val = e.value is num ? (e.value as num) * 100 : 0;
        return Chip(
          label: Text('${e.key}: ${val.toInt()}%'),
          backgroundColor: AppColors.background,
          side: const BorderSide(color: AppColors.border),
        );
      }).toList(),
    );
  }

  Widget _buildUserCard(String label, Map<String, dynamic> user) {
    final name = user['full_name'] ?? 'Unknown User';
    return Card(
      elevation: 1,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      child: Padding(
        padding: const EdgeInsets.all(12.0),
        child: Column(
          children: [
            Text(label, style: const TextStyle(fontSize: 12, color: AppColors.textSecondary)),
            const SizedBox(height: 8),
            const CircleAvatar(
              radius: 24,
              backgroundColor: AppColors.primary,
              child: Icon(Icons.person, color: Colors.white),
            ),
            const SizedBox(height: 8),
            Text(
              name,
              textAlign: TextAlign.center,
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _startChat(BuildContext context) async {
    setState(() {
      _isLoading = true;
    });

    try {
      final repo = ref.read(chatRepoProvider);
      final matchId = widget.matchData['id'] ?? widget.matchData['match_id'];
      final conv = await repo.startChat(matchId.toString(), widget.notificationId);

      if (context.mounted) {
        Navigator.push(
          context,
          MaterialPageRoute(
            builder: (context) => ChatScreen(
              conversationId: conv['id'],
              otherUserName: conv['other_user_name'] ?? 'Chat',
              otherUserAvatar: conv['other_user_avatar'],
            ),
          ),
        );
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(e.toString().replaceAll('Exception: ', '')),
            backgroundColor: AppColors.error,
          ),
        );
      }
    } finally {
      if (mounted) {
        setState(() {
          _isLoading = false;
        });
      }
    }
  }
}
