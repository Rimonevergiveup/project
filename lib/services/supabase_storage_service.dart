
import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:flutter/foundation.dart';

/// Service for uploading files to Supabase Storage
/// Replaces Cloudinary for image uploads
class SupabaseStorageService {
  static final SupabaseClient _client = Supabase.instance.client;
  static const String _bucketName = 'finder-images';

  /// Upload an image to Supabase Storage
  /// Returns the public URL of the uploaded image
  static Future<String?> uploadImage(
    Uint8List fileBytes,
    String folder, {
    String? fileName,
  }) async {
    try {
      // Generate unique filename
      final timestamp = DateTime.now().millisecondsSinceEpoch;
      final uniqueFileName =
          fileName ?? '${timestamp}_${DateTime.now().hashCode}.jpg';
      final path = '$folder/$uniqueFileName';

      // Upload to Supabase Storage
      await _client.storage
          .from(_bucketName)
          .uploadBinary(
            path,
            fileBytes,
            fileOptions: const FileOptions(
              contentType: 'image/jpeg',
              upsert: true,
            ),
          );

      // Get public URL
      final publicUrl = _client.storage.from(_bucketName).getPublicUrl(path);
      return publicUrl;
    } catch (e) {
      debugPrint('Supabase Storage upload error: $e');
      return null;
    }
  }

  /// Upload a profile image
  static Future<String?> uploadProfileImage(
    Uint8List fileBytes,
    String userId,
  ) async {
    return uploadImage(fileBytes, 'profiles', fileName: '$userId.jpg');
  }

  /// Upload a post image
  static Future<String?> uploadPostImage(
    Uint8List fileBytes,
    String postId,
  ) async {
    return uploadImage(fileBytes, 'posts', fileName: '$postId.jpg');
  }

  /// Delete an image from storage
  static Future<bool> deleteImage(String path) async {
    try {
      await _client.storage.from(_bucketName).remove([path]);
      return true;
    } catch (e) {
      debugPrint('Supabase Storage delete error: $e');
      return false;
    }
  }

  /// Get public URL for an image
  static String getPublicUrl(String path) {
    return _client.storage.from(_bucketName).getPublicUrl(path);
  }
}
