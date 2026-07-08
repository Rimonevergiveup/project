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

// Unified feed provider fetching lost/found for People and Documents
final postsProvider = FutureProvider<List<Map<String, dynamic>>>((ref) async {
  final repo = ref.watch(postRepositoryProvider);
  final filter = ref.watch(filterProvider);
  final locationFilter = ref.watch(locationFilterProvider);
  final dateFilter = ref.watch(dateFilterProvider);

  try {
    List<Map<String, dynamic>> allPosts = [];
    List<Future<List<Map<String, dynamic>>>> requests = [];

    Future<List<Map<String, dynamic>>> fetchSafe(
      Future<List<Map<String, dynamic>>> Function() fetcher,
      String itemType,
      String sourceName,
    ) async {
      try {
        final results = await fetcher();
        return results.map((p) {
          if (itemType == 'person') p['postId'] = p['id'];
          p['_itemType'] = itemType;
          return p;
        }).toList();
      } catch (e) {
        debugPrint('Failed to fetch from $sourceName repository: $e');
        return [];
      }
    }

    if (filter == 'All' || filter == 'Lost') {
      requests.add(fetchSafe(() => repo.getLostReports(limit: 50), 'person', 'Lost People'));
      requests.add(fetchSafe(() => repo.getLostDocuments(limit: 50), 'document', 'Lost Documents'));
    }
    
    if (filter == 'All' || filter == 'Found') {
      requests.add(fetchSafe(() => repo.getFoundReports(limit: 50), 'person', 'Found People'));
      requests.add(fetchSafe(() => repo.getFoundDocuments(limit: 50), 'document', 'Found Documents'));
    }

    final results = await Future.wait(requests);
    for (var res in results) {
      allPosts.addAll(res);
    }

    // Sort by createdAt descending
    allPosts.sort((a, b) {
      final dateAStr = a['createdAt'] ?? a['created_at'] ?? '';
      final dateBStr = b['createdAt'] ?? b['created_at'] ?? '';
      final dateA = DateTime.tryParse(dateAStr) ?? DateTime.fromMillisecondsSinceEpoch(0);
      final dateB = DateTime.tryParse(dateBStr) ?? DateTime.fromMillisecondsSinceEpoch(0);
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
        final postDateStr = post['last_seen_date'] ?? post['date'] ?? post['createdAt'] ?? post['created_at'] ?? '';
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
      
      if (type.toLowerCase() == 'lost') {
        await _repo.createLostDocument(
          docType: docType,
          ownerName: ownerName,
          docNumber: docNumber,
          location: location,
          date: date,
          phone: phone,
          description: description,
          imageBytes: imageBytes,
          filename: fileName,
        );
      } else {
        await _repo.createFoundDocument(
          docType: docType,
          ownerName: ownerName,
          docNumber: docNumber,
          location: location,
          date: date,
          phone: phone,
          description: description,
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

  Future<void> createPetPost({
    required String type,
    required String petType,
    String? name,
    String? breed,
    String? color,
    String? gender,
    required String location,
    String? date,
    String? phone,
    String? description,
    required Uint8List imageBytes,
  }) async {
    state = const AsyncValue.loading();
    try {
      final fileName = 'pet_${DateTime.now().millisecondsSinceEpoch}.jpg';
      
      if (type.toLowerCase() == 'lost') {
        await _repo.createLostPet(
          petType: petType,
          name: name,
          breed: breed,
          color: color,
          gender: gender,
          location: location,
          date: date,
          phone: phone,
          description: description,
          imageBytes: imageBytes,
          filename: fileName,
        );
      } else {
        await _repo.createFoundPet(
          petType: petType,
          name: name,
          breed: breed,
          color: color,
          gender: gender,
          location: location,
          date: date,
          phone: phone,
          description: description,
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

  Future<void> deletePost(String postId, String type, {String itemType = 'person'}) async {
    state = const AsyncValue.loading();
    try {
      if (itemType == 'document') {
        await _repo.deleteDocumentReport(postId);
      } else if (itemType == 'pet') {
        await _repo.deletePetReport(postId);
      } else {
        if (type.toLowerCase() == 'found') {
          await _repo.deleteFoundReport(postId);
        } else {
          await _repo.deleteLostReport(postId);
        }
      }
      _ref.invalidate(postsProvider);
      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
    }
  }
}