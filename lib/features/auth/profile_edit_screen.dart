import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/features/auth/auth_controller.dart';
import 'package:image_picker/image_picker.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/services/supabase_storage_service.dart';

class ProfileEditScreen extends ConsumerStatefulWidget {
  final Map<String, dynamic> userData;
  const ProfileEditScreen({super.key, required this.userData});

  @override
  ConsumerState<ProfileEditScreen> createState() => _ProfileEditScreenState();
}

class _ProfileEditScreenState extends ConsumerState<ProfileEditScreen> {
  late TextEditingController _nameController;
  late TextEditingController _phoneController;
  late TextEditingController _districtController;
  bool _isLoading = false;
  XFile? _selectedImage;

  @override
  void initState() {
    super.initState();
    _nameController = TextEditingController(text: widget.userData['fullName']);
    _phoneController = TextEditingController(
      text: widget.userData['phoneNumber'],
    );
    _districtController = TextEditingController(
      text: widget.userData['district'],
    );
  }

  @override
  void dispose() {
    _nameController.dispose();
    _phoneController.dispose();
    _districtController.dispose();
    super.dispose();
  }

  Future<void> _pickImage() async {
    final pickedFile = await ImagePicker().pickImage(
      source: ImageSource.gallery,
    );
    if (pickedFile != null) {
      setState(() => _selectedImage = pickedFile);
    }
  }

  Future<String?> _uploadProfileImage(Uint8List imageBytes, String uid) async {
    return await SupabaseStorageService.uploadProfileImage(imageBytes, uid);
  }

  void _save() async {
    setState(() => _isLoading = true);
    try {
      final uid = widget.userData['uid'];

      String? profileImageUrl;
      if (_selectedImage != null) {
        final imageBytes = await _selectedImage!.readAsBytes();
        profileImageUrl = await _uploadProfileImage(imageBytes, uid);
      }

      final updateData = {
        'fullName': _nameController.text.trim(),
        'phoneNumber': _phoneController.text.trim(),
        'district': _districtController.text.trim(),
      };

      if (profileImageUrl != null) {
        updateData['profileImageUrl'] = profileImageUrl;
      }

      await ref
          .read(supabaseProvider)
          .from('users')
          .update(updateData)
          .eq('uid', uid);
      if (mounted) {
        Navigator.pop(context);
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Profile updated successfully!')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Error updating profile: $e')));
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final currentProfileUrl = widget.userData['profileImageUrl'] as String?;
    final name = widget.userData['fullName'] ?? 'Unknown';
    final initials = name.isNotEmpty
        ? name.substring(0, name.contains(' ') ? 2 : 1).toUpperCase()
        : '??';

    return Scaffold(
      appBar: AppBar(title: const Text('Edit Profile')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            Center(
              child: Stack(
                children: [
                  _selectedImage != null
                      ? FutureBuilder<Uint8List>(
                          future: _selectedImage!.readAsBytes(),
                          builder: (context, snapshot) {
                            if (snapshot.hasData) {
                              return CircleAvatar(
                                radius: 50,
                                backgroundImage: MemoryImage(snapshot.data!),
                              );
                            }
                            return const CircleAvatar(
                              radius: 50,
                              child: CircularProgressIndicator(),
                            );
                          },
                        )
                      : currentProfileUrl != null
                      ? CircleAvatar(
                          radius: 50,
                          backgroundImage: NetworkImage(currentProfileUrl),
                        )
                      : CircleAvatar(
                          radius: 50,
                          backgroundColor: AppColors.primary,
                          child: Text(
                            initials,
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 24,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                  Positioned(
                    bottom: 0,
                    right: 0,
                    child: InkWell(
                      onTap: _pickImage,
                      child: Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: AppColors.primary,
                          shape: BoxShape.circle,
                          border: Border.all(color: Colors.white, width: 2),
                        ),
                        child: const Icon(
                          Icons.camera_alt,
                          color: Colors.white,
                          size: 20,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 32),
            TextField(
              controller: _nameController,
              decoration: const InputDecoration(labelText: 'Full Name'),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _phoneController,
              decoration: const InputDecoration(labelText: 'Phone Number'),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _districtController,
              decoration: const InputDecoration(labelText: 'District'),
            ),
            const SizedBox(height: 32),
            ElevatedButton(
              onPressed: _isLoading ? null : _save,
              child: _isLoading
                  ? const CircularProgressIndicator(color: Colors.white)
                  : const Text('Save Changes'),
            ),
          ],
        ),
      ),
    );
  }
}
