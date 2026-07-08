import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:finder/features/post/post_controller.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/core/localization/app_localizations.dart';

class ReportPetScreen extends ConsumerStatefulWidget {
  final String type; // 'lost' or 'found'
  const ReportPetScreen({super.key, required this.type});

  @override
  ConsumerState<ReportPetScreen> createState() => _ReportPetScreenState();
}

class _ReportPetScreenState extends ConsumerState<ReportPetScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _breedController = TextEditingController();
  final _colorController = TextEditingController();
  final _dateController = TextEditingController();
  final _locationController = TextEditingController();
  final _phoneController = TextEditingController();
  final _descriptionController = TextEditingController();
  String? _selectedGender;
  String? _selectedPetType;
  XFile? _imageFile;

  final List<String> _petTypes = ['Dog', 'Cat', 'Bird', 'Rabbit', 'Other'];
  final List<String> _genders = ['Male', 'Female', 'Unknown'];

  @override
  void dispose() {
    _nameController.dispose();
    _breedController.dispose();
    _colorController.dispose();
    _dateController.dispose();
    _locationController.dispose();
    _phoneController.dispose();
    _descriptionController.dispose();
    super.dispose();
  }

  Future<void> _pickImage() async {
    final pickedFile = await ImagePicker().pickImage(
      source: ImageSource.gallery,
    );
    if (pickedFile != null) {
      setState(() => _imageFile = pickedFile);
    }
  }

  void _submit() async {
    if (_formKey.currentState!.validate() && _selectedPetType != null) {
      Uint8List? imageBytes;
      if (_imageFile != null) {
        imageBytes = await _imageFile!.readAsBytes();
      }

      if (imageBytes == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(AppLocalizations.of(context)?.translate('upload_photo_to_search') ?? 'Please upload a photo'),
            backgroundColor: AppColors.error,
          ),
        );
        return;
      }

      try {
        await ref.read(postControllerProvider.notifier).createPetPost(
          type: widget.type,
          petType: _selectedPetType!,
          name: _nameController.text.trim(),
          breed: _breedController.text.trim(),
          color: _colorController.text.trim(),
          gender: _selectedGender,
          date: _dateController.text.trim(),
          location: _locationController.text.trim(),
          phone: _phoneController.text.trim(),
          description: _descriptionController.text.trim(),
          imageBytes: imageBytes,
        );

        if (mounted) {
          showDialog(
            context: context,
            barrierDismissible: false,
            builder: (context) => AlertDialog(
              title: Text(AppLocalizations.of(context)?.translate('success') ?? 'Success'),
              content: Text(
                AppLocalizations.of(context)?.translate('post_created') ?? 'Post created successfully.',
              ),
              actions: [
                TextButton(
                  onPressed: () {
                    Navigator.of(context).pop(); // Close dialog
                    Navigator.of(context).pop(); // Back to selection
                    Navigator.of(context).pop(); // Back to home
                  },
                  child: Text(AppLocalizations.of(context)?.translate('ok') ?? 'OK'),
                ),
              ],
            ),
          );
        }
      } catch (e) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(e.toString())),
          );
        }
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final isLoading = ref.watch(postControllerProvider).isLoading;
    final isLost = widget.type == 'lost';

    return Scaffold(
      appBar: AppBar(
        title: Text(isLost ? 'Report Lost Pet' : 'Report Found Pet'),
      ),
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            // Image Picker
            GestureDetector(
              onTap: _pickImage,
              child: Container(
                height: 200,
                decoration: BoxDecoration(
                  color: Colors.grey[200],
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: Colors.grey[300]!),
                ),
                child: _imageFile != null
                    ? ClipRRect(
                        borderRadius: BorderRadius.circular(12),
                        child: kIsWeb
                            ? Image.network(_imageFile!.path, fit: BoxFit.cover)
                            : Image.asset(_imageFile!.path, fit: BoxFit.cover),
                      )
                    : Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.add_a_photo, size: 50, color: Colors.grey[400]),
                          const SizedBox(height: 8),
                          Text('Upload Pet Photo', style: TextStyle(color: Colors.grey[600])),
                        ],
                      ),
              ),
            ),
            const SizedBox(height: 24),

            // Pet Type Dropdown
            DropdownButtonFormField<String>(
              value: _selectedPetType,
              decoration: const InputDecoration(labelText: 'Pet Type *', border: OutlineInputBorder()),
              items: _petTypes.map((t) => DropdownMenuItem(value: t, child: Text(t))).toList(),
              onChanged: (val) => setState(() => _selectedPetType = val),
              validator: (val) => val == null ? 'Please select a pet type' : null,
            ),
            const SizedBox(height: 16),

            // Pet Name
            TextFormField(
              controller: _nameController,
              decoration: const InputDecoration(labelText: 'Pet Name (if known)', border: OutlineInputBorder()),
            ),
            const SizedBox(height: 16),

            // Breed and Color Row
            Row(
              children: [
                Expanded(
                  child: TextFormField(
                    controller: _breedController,
                    decoration: const InputDecoration(labelText: 'Breed', border: OutlineInputBorder()),
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: TextFormField(
                    controller: _colorController,
                    decoration: const InputDecoration(labelText: 'Color', border: OutlineInputBorder()),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),

            // Gender Dropdown
            DropdownButtonFormField<String>(
              value: _selectedGender,
              decoration: const InputDecoration(labelText: 'Gender', border: OutlineInputBorder()),
              items: _genders.map((g) => DropdownMenuItem(value: g, child: Text(g))).toList(),
              onChanged: (val) => setState(() => _selectedGender = val),
            ),
            const SizedBox(height: 16),

            // Location
            TextFormField(
              controller: _locationController,
              decoration: const InputDecoration(labelText: 'Location (Division, District) *', border: OutlineInputBorder()),
              validator: (val) => val == null || val.isEmpty ? 'Required' : null,
            ),
            const SizedBox(height: 16),
            
            // Date
            TextFormField(
              controller: _dateController,
              decoration: const InputDecoration(labelText: 'Date (Last seen/Found)', border: OutlineInputBorder()),
            ),
            const SizedBox(height: 16),

            // Phone Number
            TextFormField(
              controller: _phoneController,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(labelText: 'Contact Phone Number', border: OutlineInputBorder()),
            ),
            const SizedBox(height: 16),

            // Description
            TextFormField(
              controller: _descriptionController,
              maxLines: 4,
              decoration: const InputDecoration(labelText: 'Additional Description', border: OutlineInputBorder()),
            ),
            const SizedBox(height: 32),

            // Submit Button
            SizedBox(
              height: 50,
              child: ElevatedButton(
                onPressed: isLoading ? null : _submit,
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppColors.primary,
                  foregroundColor: Colors.white,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                ),
                child: isLoading
                    ? const CircularProgressIndicator(color: Colors.white)
                    : Text(AppLocalizations.of(context)?.translate('submit_report') ?? 'Submit Report', style: const TextStyle(fontSize: 16)),
              ),
            ),
            const SizedBox(height: 32),
          ],
        ),
      ),
    );
  }
}
