import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:finder/features/post/post_repository.dart';

final filterProvider = StateProvider<String>((ref) => 'All');
final locationFilterProvider = StateProvider<String?>((ref) => null);
final dateFilterProvider = StateProvider<String?>((ref) => null);

final postRepositoryProvider = Provider<PostRepository>((ref) {
  return PostRepository();
});

// Unified feed provider fetching both lost and found from FastAPI
final postsProvider = FutureProvider<List<Map<String, dynamic>>>((ref) async {
  final repo = ref.watch(postRepositoryProvider);
  final filter = ref.watch(filterProvider);
  final locationFilter = ref.watch(locationFilterProvider);
  final dateFilter = ref.watch(dateFilterProvider);

  try {
    List<Map<String, dynamic>> allPosts = [];

    if (filter == 'All' || filter == 'Lost') {
      final lost = await repo.getLostReports(limit: 100); // Pagination could be added later
      allPosts.addAll(lost);
    }
    
    if (filter == 'All' || filter == 'Found') {
      final found = await repo.getFoundReports(limit: 100);
      allPosts.addAll(found);
    }

    // Sort by created_at descending
    allPosts.sort((a, b) {
      final dateA = DateTime.tryParse(a['created_at'] ?? '') ?? DateTime.fromMillisecondsSinceEpoch(0);
      final dateB = DateTime.tryParse(b['created_at'] ?? '') ?? DateTime.fromMillisecondsSinceEpoch(0);
      return dateB.compareTo(dateA);
    });

    // Apply location filter locally
    if (locationFilter != null && locationFilter.isNotEmpty) {
      allPosts = allPosts.where((post) {
        final loc = (post['last_seen_location'] ?? post['location'] ?? post['district'] ?? '').toString().toLowerCase();
        return loc.contains(locationFilter.toLowerCase());
      }).toList();
    }

    // Apply date filter locally
    if (dateFilter != null && dateFilter.isNotEmpty) {
      allPosts = allPosts.where((post) {
        final postDateStr = post['last_seen_date'] ?? post['created_at'] ?? '';
        if (postDateStr.isEmpty) return false;
        
        try {
          final inputFormat = DateFormat('MM/dd/yyyy');
          final filterDate = inputFormat.parse(dateFilter);
          DateTime? postDate = DateTime.tryParse(postDateStr);
          if (postDate != null) {
            return postDate.year == filterDate.year && 
                   postDate.month == filterDate.month && 
                   postDate.day == filterDate.day;
          }
          return false;
        } catch (e) {
          return false;
        }
      }).toList();
    }

    return allPosts.map((post) {
      post['postId'] = post['id'];
      post['type'] = post.containsKey('status') && post['status'] != null 
          ? (post['status'].toString().toLowerCase().contains('found') ? 'found' : 'lost') 
          : 'lost'; 
      return post;
    }).toList();
  } catch (e) {
    debugPrint('Unified feed fetch failed: $e');
    rethrow;
  }
});

// For dummy backwards compatibility where documentsProvider might be accessed
final documentsProvider = FutureProvider<List<Map<String, dynamic>>>((ref) async => []);

final postControllerProvider = StateNotifierProvider<PostController, AsyncValue<void>>((ref) {
  return PostController(
    repo: ref.watch(postRepositoryProvider), 
    ref: ref
  );
});

class PostController extends StateNotifier<AsyncValue<void>> {
  final PostRepository _repo;
  final Ref _ref;

  PostController({required PostRepository repo, required Ref ref})
    : _repo = repo,
      _ref = ref,
      super(const AsyncValue.data(null));

  Future<void> createPost({
    required String type,
    required String name,
    required String age,
    required String gender,
    required String date,
    required String location,
    required String phone,
    required String description,
    required Uint8List imageBytes,
  }) async {
    state = const AsyncValue.loading();
    try {
      final fileName = '${DateTime.now().millisecondsSinceEpoch}.jpg';
      
      if (type.toLowerCase() == 'found') {
        await _repo.createFoundReport(
          fullName: name,
          age: int.tryParse(age) ?? 0,
          gender: gender,
          division: location, // Mapping generic location to division for now
          district: location, 
          description: description,
          lastSeenDate: date,
          lastSeenLocation: location,
          contactNumber: phone,
          imageBytes: imageBytes,
          filename: fileName,
        );
      } else {
        await _repo.createLostReport(
          fullName: name,
          age: int.tryParse(age) ?? 0,
          gender: gender,
          division: location,
          district: location,
          description: description,
          lastSeenDate: date,
          lastSeenLocation: location,
          contactNumber: phone,
          imageBytes: imageBytes,
          filename: fileName,
        );
      }

      _ref.invalidate(postsProvider);
      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
      rethrow;
    }
  }

  Future<void> createDocumentPost({
    required String type,
    required String docType,
    String? ownerName,
    String? docNumber,
    required String location,
    String? date,
    String? phone,
    String? description,
    required Uint8List imageBytes,
  }) async {
    state = const AsyncValue.loading();
    try {
      final fileName = 'doc_${DateTime.now().millisecondsSinceEpoch}.jpg';
      
      // Since backend doesn't have a specific Document endpoint, we store it as a Found report
      await _repo.createFoundReport(
        fullName: ownerName ?? 'Unknown Document Owner',
        age: 0,
        gender: 'Unknown',
        division: location,
        district: location,
        description: 'Document Type: $docType. Document Number: $docNumber. ${description ?? ''}',
        lastSeenDate: date,
        lastSeenLocation: location,
        contactNumber: phone,
        imageBytes: imageBytes,
        filename: fileName,
      );

      _ref.invalidate(postsProvider);
      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
      rethrow;
    }
  }

  Future<void> deletePost(String postId, String type) async {
    state = const AsyncValue.loading();
    try {
      if (type.toLowerCase() == 'found') {
        await _repo.deleteFoundReport(postId);
      } else {
        await _repo.deleteLostReport(postId);
      }
      _ref.invalidate(postsProvider);
      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
    }
  }
}