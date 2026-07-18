import 'dart:async'; // Added for StreamController
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/features/auth/auth_controller.dart';
import 'package:finder/shared/post_card.dart';
import 'package:finder/shared/document_card.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

// FIX: Created a new combined provider that fetches BOTH People posts AND Documents
final userPostsProvider =
    StreamProvider.family<List<Map<String, dynamic>>, String?>((ref, typeFilter) {
  final user = ref.watch(authControllerProvider).value;
  if (user == null) return Stream.value([]);

  final supabase = Supabase.instance.client;
  final controller = StreamController<List<Map<String, dynamic>>>();

  // Local state to hold data from both tables
  List<Map<String, dynamic>> currentPosts = [];
  List<Map<String, dynamic>> currentDocs = [];

  // Function to merge, filter, sort, and emit the combined list
  void emitCombined() {
    var combined = [...currentPosts, ...currentDocs];

    // Apply Lost/Found filter if selected
    if (typeFilter != null && typeFilter.isNotEmpty) {
      combined = combined.where((item) => item['type'] == typeFilter).toList();
    }

    // Sort by newest first
    combined.sort((a, b) {
      final dateA = DateTime.tryParse(a['createdAt'] ?? '') ?? DateTime(2000);
      final dateB = DateTime.tryParse(b['createdAt'] ?? '') ?? DateTime(2000);
      return dateB.compareTo(dateA);
    });

    if (!controller.isClosed) {
      controller.add(combined);
    }
  }

  // 1. Listen to People Posts
  final StreamSubscription postsSub = supabase
      .from('posts')
      .stream(primaryKey: ['id'])
      .eq('authorId', user.id)
      .listen((data) {
    currentPosts = data
        // Hide soft-deleted reports (deleted_at is set on soft delete).
        .where((p) => p['deleted_at'] == null)
        .map((p) {
      p['postId'] = p['id'];
      p['_itemType'] = 'person';
      return p;
    }).toList();
    emitCombined();
  });

  // 2. Listen to Documents
  final StreamSubscription docsSub = supabase
      .from('documents')
      .stream(primaryKey: ['id'])
      .eq('authorId', user.id)
      .listen((data) {
    currentDocs = data
        // Hide soft-deleted documents.
        .where((d) => d['deleted_at'] == null)
        .map((d) {
      d['_itemType'] = 'document';
      return d;
    }).toList();
    emitCombined();
  });


  // Clean up the streams AND the outer controller when the provider is
  // disposed. Without cancelling the underlying Supabase subscriptions, each
  // navigation into UserPostsScreen leaks two Realtime listeners.
  ref.onDispose(() {
    postsSub.cancel();
    docsSub.cancel();
    controller.close();
  });

  return controller.stream;
});

class UserPostsScreen extends ConsumerWidget {
  final String? typeFilter; // 'lost', 'found', or null for all
  final String title;

  const UserPostsScreen({super.key, this.typeFilter, required this.title});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final postsAsync = ref.watch(userPostsProvider(typeFilter));

    return Scaffold(
      appBar: AppBar(title: Text(title), centerTitle: true),
      body: postsAsync.when(
        data: (posts) {
          if (posts.isEmpty) {
            return Center(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(
                    Icons.article_outlined,
                    size: 80,
                    color: AppColors.secondary.withValues(alpha: 0.5),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'No ${typeFilter ?? ''} posts yet',
                    style: const TextStyle(
                      fontSize: 18,
                      color: AppColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Create a post to get started',
                    style: TextStyle(
                      fontSize: 14,
                      color: AppColors.textSecondary.withValues(alpha: 0.7),
                    ),
                  ),
                ],
              ),
            );
          }

          return ListView.builder(
            padding: const EdgeInsets.all(16),
            itemCount: posts.length,
            itemBuilder: (context, index) {
              final item = posts[index];
              if (item['_itemType'] == 'person') {
                return PostCard(post: item);
              } else {
                return DocumentCard(doc: item);
              }
            },
          );
        },
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, stack) => Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.error_outline, size: 60, color: AppColors.error),
              const SizedBox(height: 16),
              Text('Error loading posts: $err'),
            ],
          ),
        ),
      ),
    );
  }
}