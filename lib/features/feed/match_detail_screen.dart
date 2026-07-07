import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/features/auth/auth_controller.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:finder/features/feed/match_repository.dart';

final matchRepoProvider = Provider<MatchRepository>((ref) {
  return MatchRepository();
});

class MatchDetailScreen extends ConsumerStatefulWidget {
  final Map<String, dynamic> notificationData;

  const MatchDetailScreen({super.key, required this.notificationData});

  @override
  ConsumerState<MatchDetailScreen> createState() => _MatchDetailScreenState();
}

class _MatchDetailScreenState extends ConsumerState<MatchDetailScreen> {
  bool _isLoading = false;

  Map<String, dynamic> get data => widget.notificationData;

  String get matchType => data['match_type'] ?? 'person';
  double get matchScore => (data['match_score'] as num?)?.toDouble() ?? 0.0;
  double? get faceSimilarity => (data['face_similarity'] as num?)?.toDouble();
  double? get nlpSimilarity => (data['nlp_similarity'] as num?)?.toDouble();
  String? get contactName => data['contact_name'];
  String? get contactPhone => data['contact_phone'];
  String? get matchPostId => data['match_post_id'] ?? data['match_doc_id'];

  @override
  Widget build(BuildContext context) {
    final scorePercent = (matchScore * 100).toInt();

    return Scaffold(
      appBar: AppBar(
        title: Text(matchType == 'document' ? 'Document Match' : 'Person Match'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Match Score Card
            _buildMatchScoreCard(scorePercent),
            const SizedBox(height: 20),

            // Similarity Breakdown
            if (matchType == 'person') ...[
              _buildSimilarityBreakdown(),
              const SizedBox(height: 20),
            ],

            // Contact Information
            if (contactName != null || contactPhone != null) ...[
              _buildContactCard(),
              const SizedBox(height: 20),
            ],

            // Action Buttons
            _buildActionButtons(),
            const SizedBox(height: 16),

            // Info note
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.blue.withValues(alpha: 0.08),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: Colors.blue.withValues(alpha: 0.2)),
              ),
              child: Row(
                children: [
                  const Icon(Icons.info_outline, color: Colors.blue, size: 20),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'AI-generated match scores are approximate. Please verify the match in person before sharing sensitive information.',
                      style: TextStyle(
                        color: Colors.blue[800],
                        fontSize: 12,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildMatchScoreCard(int scorePercent) {
    Color scoreColor;
    String scoreLabel;
    if (scorePercent >= 80) {
      scoreColor = const Color(0xFF27AE60);
      scoreLabel = 'Very Strong Match';
    } else if (scorePercent >= 60) {
      scoreColor = const Color(0xFFF39C12);
      scoreLabel = 'Good Match';
    } else if (scorePercent >= 40) {
      scoreColor = const Color(0xFFE67E22);
      scoreLabel = 'Possible Match';
    } else {
      scoreColor = AppColors.error;
      scoreLabel = 'Weak Match';
    }

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            scoreColor.withValues(alpha: 0.1),
            scoreColor.withValues(alpha: 0.05),
          ],
        ),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: scoreColor.withValues(alpha: 0.3)),
      ),
      child: Column(
        children: [
          Icon(
            matchType == 'document' ? Icons.description : Icons.face,
            size: 48,
            color: scoreColor,
          ),
          const SizedBox(height: 12),
          Text(
            '$scorePercent%',
            style: TextStyle(
              fontSize: 48,
              fontWeight: FontWeight.bold,
              color: scoreColor,
            ),
          ),
          Text(
            scoreLabel,
            style: TextStyle(
              fontSize: 16,
              color: scoreColor,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            matchType == 'document'
                ? 'Document Similarity Score'
                : 'AI Match Confidence',
            style: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
          ),
        ],
      ),
    );
  }

  Widget _buildSimilarityBreakdown() {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Theme.of(context).cardColor,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Similarity Breakdown',
            style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 16),
          if (faceSimilarity != null)
            _buildProgressRow(
              'Face Recognition',
              faceSimilarity!,
              Icons.face,
              AppColors.primary,
            ),
          if (nlpSimilarity != null) ...[
            const SizedBox(height: 12),
            _buildProgressRow(
              'Description Match',
              nlpSimilarity!,
              Icons.text_fields,
              const Color(0xFF9B59B6),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildProgressRow(
    String label,
    double value,
    IconData icon,
    Color color,
  ) {
    final percent = (value * 100).toInt();
    return Row(
      children: [
        Icon(icon, size: 20, color: color),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(label, style: const TextStyle(fontSize: 13)),
                  Text(
                    '$percent%',
                    style: TextStyle(
                      fontWeight: FontWeight.bold,
                      color: color,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              LinearProgressIndicator(
                value: value,
                backgroundColor: color.withValues(alpha: 0.1),
                valueColor: AlwaysStoppedAnimation<Color>(color),
                minHeight: 6,
                borderRadius: BorderRadius.circular(3),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildContactCard() {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Theme.of(context).cardColor,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Contact Information',
            style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 12),
          if (contactName != null)
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: CircleAvatar(
                backgroundColor: AppColors.primary.withValues(alpha: 0.1),
                child: Text(
                  contactName![0].toUpperCase(),
                  style: const TextStyle(
                    color: AppColors.primary,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ),
              title: Text(contactName!, style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: contactPhone != null ? Text(contactPhone!) : null,
            ),
          if (contactPhone != null) ...[
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () => _makeCall(contactPhone!),
                    icon: const Icon(Icons.phone),
                    label: const Text('Call'),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: AppColors.success,
                      side: const BorderSide(color: AppColors.success),
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () => _sendSMS(contactPhone!),
                    icon: const Icon(Icons.message),
                    label: const Text('SMS'),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: AppColors.primary,
                      side: const BorderSide(color: AppColors.primary),
                    ),
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildActionButtons() {
    return Column(
      children: [
        SizedBox(
          width: double.infinity,
          child: ElevatedButton.icon(
            onPressed: _isLoading ? null : () => _respondToMatch('confirmed'),
            icon: const Icon(Icons.check_circle),
            label: const Text('Confirm Match'),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.success,
              padding: const EdgeInsets.symmetric(vertical: 14),
            ),
          ),
        ),
        const SizedBox(height: 10),
        SizedBox(
          width: double.infinity,
          child: OutlinedButton.icon(
            onPressed: _isLoading ? null : () => _respondToMatch('rejected'),
            icon: const Icon(Icons.cancel),
            label: const Text('Not a Match'),
            style: OutlinedButton.styleFrom(
              foregroundColor: AppColors.error,
              side: const BorderSide(color: AppColors.error),
              padding: const EdgeInsets.symmetric(vertical: 14),
            ),
          ),
        ),
      ],
    );
  }

  Future<void> _respondToMatch(String response) async {
    final user = ref.read(authControllerProvider).value;
    if (user == null) return;

    final matchId = data['match_id'] ?? data['id'];
    if (matchId == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Error: Match ID is missing'), backgroundColor: AppColors.error),
      );
      return;
    }

    setState(() => _isLoading = true);

    try {
      final repo = ref.read(matchRepoProvider);
      if (response == 'confirmed') {
        await repo.confirmMatch(matchId.toString());
      } else {
        await repo.rejectMatch(matchId.toString());
      }

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              response == 'confirmed'
                  ? '✅ Match confirmed! Contact info has been shared.'
                  : '❌ Match declined.',
            ),
            backgroundColor: response == 'confirmed' ? AppColors.success : AppColors.error,
          ),
        );
        Navigator.pop(context);
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Error: $e'), backgroundColor: AppColors.error),
        );
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _makeCall(String phone) async {
    final uri = Uri.parse('tel:$phone');
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri);
    }
  }

  Future<void> _sendSMS(String phone) async {
    final uri = Uri.parse('sms:$phone');
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri);
    }
  }
}
