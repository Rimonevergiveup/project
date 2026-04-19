import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:finder/features/auth/auth_controller.dart';
import 'package:finder/services/supabase_storage_service.dart';

final filterProvider = StateProvider<String>((ref) => 'All');
final locationFilterProvider = StateProvider<String?>((ref) => null);
final dateFilterProvider = StateProvider<String?>((ref) => null);

// Person posts provider
final postsProvider = StreamProvider<List<Map<String, dynamic>>>((ref) async* {
  final supabase = ref.watch(supabaseProvider);
  final filter = ref.watch(filterProvider);
  final locationFilter = ref.watch(locationFilterProvider);
  final dateFilter = ref.watch(dateFilterProvider);

  // Initial fetch
  try {
    final initialData = await supabase.from('posts').select().order('createdAt', ascending: false);
    yield _processPostList(initialData, filter, locationFilter, dateFilter);
  } catch (e) {
    debugPrint('Initial fetch failed: $e');
  }

  // Realtime updates
  try {
    final stream = supabase
        .from('posts')
        .stream(primaryKey: ['id'])
        .order('createdAt', ascending: false)
        .handleError((e) {
          debugPrint('Posts realtime connection issue: $e');
        });

    yield* stream.map((data) => _processPostList(data, filter, locationFilter, dateFilter));
  } catch (e) {
    if (e is RealtimeSubscribeException) {
      debugPrint('Realtime timed out, staying with REST data');
    } else {
      rethrow;
    }
  }
});

List<Map<String, dynamic>> _processPostList(List<Map<String, dynamic>> data, String filter, String? locationFilter, String? dateFilter) {
  var list = data.toList();

  if (filter != 'All') {
    list = list.where((post) => post['type'] == filter.toLowerCase()).toList();
  }

  if (locationFilter != null && locationFilter.isNotEmpty) {
    list = list.where((post) => (post['location'] as String).toLowerCase().contains(
      locationFilter.toLowerCase(),
    )).toList();
  }

  if (dateFilter != null && dateFilter.isNotEmpty) {
    list = list.where((post) {
      final postDateStr = post['date'] as String?;
      if (postDateStr == null || postDateStr.isEmpty) return false;
      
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

  return list.map((post) {
    post['postId'] = post['id'];
    return post;
  }).toList();
}

// Document posts provider
final documentsProvider = StreamProvider<List<Map<String, dynamic>>>((ref) async* {
  final supabase = ref.watch(supabaseProvider);
  final filter = ref.watch(filterProvider);
  final locationFilter = ref.watch(locationFilterProvider);
  final dateFilter = ref.watch(dateFilterProvider);

  // Initial fetch
  try {
    final initialData = await supabase.from('documents').select().order('createdAt', ascending: false);
    yield _processDocList(initialData, filter, locationFilter, dateFilter);
  } catch (e) {
    debugPrint('Docs initial fetch failed: $e');
  }

  try {
    final stream = supabase
        .from('documents')
        .stream(primaryKey: ['id'])
        .order('createdAt', ascending: false)
        .handleError((e) {
          debugPrint('Docs realtime connection issue: $e');
        });

    yield* stream.map((data) => _processDocList(data, filter, locationFilter, dateFilter));
  } catch (e) {
    debugPrint('Docs realtime failed: $e');
  }
});

List<Map<String, dynamic>> _processDocList(List<Map<String, dynamic>> data, String filter, String? locationFilter, String? dateFilter) {
  var list = data.toList();

  if (filter != 'All') {
    list = list.where((doc) => doc['type'] == filter.toLowerCase()).toList();
  }

  if (locationFilter != null && locationFilter.isNotEmpty) {
    list = list.where((doc) => (doc['location'] as String).toLowerCase().contains(
      locationFilter.toLowerCase(),
    )).toList();
  }

  if (dateFilter != null && dateFilter.isNotEmpty) {
    list = list.where((doc) {
      final docDateStr = doc['date'] as String?;
      if (docDateStr == null || docDateStr.isEmpty) return false;
      
      try {
        final inputFormat = DateFormat('MM/dd/yyyy');
        final filterDate = inputFormat.parse(dateFilter);
        DateTime? docDate = DateTime.tryParse(docDateStr);
        if (docDate != null) {
          return docDate.year == filterDate.year && 
                 docDate.month == filterDate.month && 
                 docDate.day == filterDate.day;
        }
        return false;
      } catch (e) {
        return false;
      }
    }).toList();
  }

  return list;
}

// Comments provider for a specific item (post or document)
final commentsProvider = StreamProvider.family<List<Map<String, dynamic>>, String>((ref, id) {
  final supabase = ref.watch(supabaseProvider);
  
  return supabase
      .from('comments')
      .stream(primaryKey: ['id'])
      .order('created_at', ascending: true)
      .map((data) {
        return data.where((comment) => 
          comment['post_id'] == id || comment['doc_id'] == id
        ).toList();
      });
});
// Dummy provider for presentation (AI matches disabled)
final matchesProvider = FutureProvider<List<Map<String, dynamic>>>((ref) async => []);

final postControllerProvider =
    StateNotifierProvider<PostController, AsyncValue<void>>((ref) {
      return PostController(supabase: ref.watch(supabaseProvider), ref: ref);
    });

class PostController extends StateNotifier<AsyncValue<void>> {
  final SupabaseClient _supabase;
  final Ref _ref;

  PostController({required SupabaseClient supabase, required Ref ref})
    : _supabase = supabase,
      _ref = ref,
      super(const AsyncValue.data(null));

  Future<String?> _uploadImage(Uint8List imageBytes, String path) async {
    return await SupabaseStorageService.uploadPostImage(imageBytes, path);
  }

  Future<void> createPost({
    required String type,
    required String name,
    required String age,
    required String gender,
    required String date,
    required String location,
    required String phone,
    required String description,
    Uint8List? imageBytes,
  }) async {
    state = const AsyncValue.loading();
    try {
      final user = _ref.read(authControllerProvider).value;
      if (user == null) throw Exception('User not logged in');

      String? imageUrl;
      if (imageBytes != null) {
        final fileName = '${DateTime.now().millisecondsSinceEpoch}.jpg';
        imageUrl = await _uploadImage(imageBytes, 'posts/$fileName');
      }

      await _supabase
          .from('posts')
          .insert({
            'type': type,
            'name': name,
            'age': age,
            'gender': gender,
            'date': date,
            'location': location,
            'phone': phone,
            'description': description,
            'imageUrl': imageUrl,
            'authorId': user.id,
            'supportCount': 0,
            'supporters': [],
            'createdAt': DateTime.now().toIso8601String(),
          });

      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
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
    Uint8List? imageBytes,
  }) async {
    state = const AsyncValue.loading();
    try {
      final user = _ref.read(authControllerProvider).value;
      if (user == null) throw Exception('User not logged in');

      String? imageUrl;
      if (imageBytes != null) {
        final fileName = 'doc_${DateTime.now().millisecondsSinceEpoch}.jpg';
        imageUrl = await _uploadImage(imageBytes, 'documents/$fileName');
      }

      await _supabase
          .from('documents')
          .insert({
            'type': type,
            'doc_type': docType,
            'owner_name': ownerName,
            'doc_number': docNumber,
            'location': location,
            'date': date,
            'phone': phone,
            'description': description,
            'imageUrl': imageUrl,
            'authorId': user.id,
            'supportCount': 0,
            'supporters': [],
            'createdAt': DateTime.now().toIso8601String(),
          });

      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
    }
  }

  Future<void> toggleSupport(String postId, String userId) async {
    try {
      final response = await _supabase
          .from('posts')
          .select('supporters, supportCount')
          .eq('id', postId)
          .single();
          
      final supporters = List<String>.from(response['supporters'] ?? []);
      int supportCount = response['supportCount'] ?? 0;

      if (supporters.contains(userId)) {
        supporters.remove(userId);
        supportCount = (supportCount - 1).clamp(0, 999999);
      } else {
        supporters.add(userId);
        supportCount += 1;
      }

      await _supabase
          .from('posts')
          .update({'supporters': supporters, 'supportCount': supportCount})
          .eq('id', postId);
      
      _ref.invalidate(postsProvider);
    } catch (e) {
      debugPrint('Support toggle failed: $e');
    }
  }

  Future<void> toggleDocumentSupport(String docId, String userId) async {
    try {
      final response = await _supabase
          .from('documents')
          .select('supporters, supportCount')
          .eq('id', docId)
          .single();
          
      final supporters = List<String>.from(response['supporters'] ?? []);
      int supportCount = response['supportCount'] ?? 0;

      if (supporters.contains(userId)) {
        supporters.remove(userId);
        supportCount = (supportCount - 1).clamp(0, 999999);
      } else {
        supporters.add(userId);
        supportCount += 1;
      }

      await _supabase
          .from('documents')
          .update({'supporters': supporters, 'supportCount': supportCount})
          .eq('id', docId);
      
      _ref.invalidate(documentsProvider);
    } catch (e) {
      debugPrint('Document support toggle failed: $e');
    }
  }

  Future<void> deletePost(String postId) async {
    state = const AsyncValue.loading();
    try {
      await _supabase.from('posts').delete().eq('id', postId);
      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
    }
  }

  Future<void> deleteDocument(String docId) async {
    state = const AsyncValue.loading();
    try {
      await _supabase.from('documents').delete().eq('id', docId);
      state = const AsyncValue.data(null);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
    }
  }

  Future<void> addComment({String? postId, String? docId, required String text}) async {
    try {
      final user = _ref.read(authControllerProvider).value;
      if (user == null) return;

      await _supabase.from('comments').insert({
        'post_id': postId ?? '',
        'doc_id': docId ?? '',
        'author_id': user.id,
        'text': text,
        'created_at': DateTime.now().toIso8601String(),
      });
    } catch (e) {
      debugPrint('Failed to add comment: $e');
    }
  }
}