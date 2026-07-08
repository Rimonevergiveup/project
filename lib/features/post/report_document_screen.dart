import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'dart:typed_data';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/features/post/post_controller.dart';
import 'package:finder/core/localization/app_localizations.dart';
import 'package:dio/dio.dart' as dio;
import 'package:finder/core/network/dio_client.dart';
import 'package:http_parser/http_parser.dart';

class ReportDocumentScreen extends ConsumerStatefulWidget {
  final String type; // 'lost' or 'found'

  const ReportDocumentScreen({super.key, required this.type});

  @override
  ConsumerState<ReportDocumentScreen> createState() =>
      _ReportDocumentScreenState();
}

class _ReportDocumentScreenState extends ConsumerState<ReportDocumentScreen> {
  final _formKey = GlobalKey<FormState>();
  final _ownerNameController = TextEditingController();
  final _docNumberController = TextEditingController();
  final _locationController = TextEditingController();
  final _phoneController = TextEditingController();
  final _descriptionController = TextEditingController();
  final _dateController = TextEditingController();

  Uint8List? _imageBytes;
  String _selectedDocType = 'nid';
  bool _isOcrLoading = false;

  final List<Map<String, String>> _docTypes = [
    {'value': 'nid', 'label': 'National ID (NID)'},
    {'value': 'passport', 'label': 'Passport'},
    {'value': 'birth_certificate', 'label': 'Birth Certificate'},
    {'value': 'driving_license', 'label': 'Driving License'},
    {'value': 'student_id', 'label': 'Student ID'},
    {'value': 'other', 'label': 'Other Document'},
  ];

  @override
  void dispose() {
    _ownerNameController.dispose();
    _docNumberController.dispose();
    _locationController.dispose();
    _phoneController.dispose();
    _descriptionController.dispose();
    _dateController.dispose();
    super.dispose();
  }

  Future<void> _pickImage() async {
    final picker = ImagePicker();
    final image = await picker.pickImage(source: ImageSource.gallery, maxWidth: 1200);
    if (image != null) {
      final bytes = await image.readAsBytes();
      setState(() => _imageBytes = bytes);
    }
  }

  Future<void> _takePhoto() async {
    final picker = ImagePicker();
    final image = await picker.pickImage(source: ImageSource.camera, maxWidth: 1200);
    if (image != null) {
      final bytes = await image.readAsBytes();
      setState(() => _imageBytes = bytes);
    }
  }

  Future<void> _runOCRAutoFill() async {
    if (_imageBytes == null) return;
    setState(() => _isOcrLoading = true);

    try {
      final client = DioClient().dio;
      final formData = dio.FormData.fromMap({
        'image': dio.MultipartFile.fromBytes(
          _imageBytes!,
          filename: 'document_scan.jpg',
          contentType: MediaType('image', 'jpeg'),
        ),
      });

      final response = await client.post(
        '/api/ocr/extract', 
        data: formData,
        options: dio.Options(receiveTimeout: const Duration(seconds: 180)),
      );

      if (response.statusCode == 200) {
        final responseData = response.data;
        // The backend returns { success, confidence, document_type, recognized_fields, missing_fields, warnings }
        final recognizedFields = responseData['recognized_fields'] as Map<String, dynamic>? ?? {};
        final missingFields = responseData['missing_fields'] as List<dynamic>? ?? [];
        
        setState(() {
          final ownerName = recognizedFields['full_name'];
          if (ownerName != null && ownerName.toString().isNotEmpty) {
            _ownerNameController.text = ownerName.toString();
          }
          final docNumber = recognizedFields['document_number'];
          if (docNumber != null && docNumber.toString().isNotEmpty) {
            _docNumberController.text = docNumber.toString();
          }
        });

        if (mounted) {
          final bool hasMissing = missingFields.isNotEmpty;
          final String message = hasMissing
              ? '✨ Form partially auto-filled. Please fill missing fields.'
              : '✨ Form auto-filled successfully!';
          
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(message),
              backgroundColor: hasMissing ? Colors.orange : AppColors.success,
            ),
          );
        }
      } else {
        throw Exception('Server returned status: ${response.statusCode}');
      }
    } catch (e) {
      debugPrint('OCR extraction error: $e');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('OCR extraction failed: $e'),
            backgroundColor: AppColors.error,
          ),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isOcrLoading = false);
      }
    }
  }

  Future<void> _submitForm() async {
    final l10n = AppLocalizations.of(context)!;
    if (!_formKey.currentState!.validate()) return;

    if (_imageBytes == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(l10n.translate('upload_photo_to_search')),
          backgroundColor: AppColors.error,
        ),
      );
      return;
    }

    try {
      await ref.read(postControllerProvider.notifier).createDocumentPost(
      type: widget.type,
      docType: _selectedDocType,
      ownerName: _ownerNameController.text.trim(),
      docNumber: _docNumberController.text.trim(),
      location: _locationController.text.trim(),
      date: _dateController.text.trim(),
      phone: _phoneController.text.trim(),
      description: _descriptionController.text.trim(),
      imageBytes: _imageBytes ?? Uint8List(0),
    );

    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            widget.type == 'lost'
                ? 'Lost document report submitted! AI will search for matches.'
                : 'Found document report submitted! AI will search for the owner.',
          ),
          backgroundColor: AppColors.success,
        ),
      );
      Navigator.of(context).popUntil((route) => route.isFirst);
    }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Error: $e'),
            backgroundColor: AppColors.error,
          ),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final isLost = widget.type == 'lost';
    final isLoading = ref.watch(postControllerProvider).isLoading;

    return Scaffold(
      appBar: AppBar(
        title: Text(isLost ? l10n.translate('lost_document') : l10n.translate('found_document')),
      ),
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            // Header card
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  colors: isLost
                      ? [const Color(0xFFFF6B6B), const Color(0xFFEE5A24)]
                      : [const Color(0xFF26de81), const Color(0xFF20bf6b)],
                ),
                borderRadius: BorderRadius.circular(16),
              ),
              child: Row(
                children: [
                  Icon(
                    isLost ? Icons.description_outlined : Icons.find_in_page,
                    color: Colors.white, size: 36,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          isLost ? l10n.translate('lost_document') : l10n.translate('found_document'),
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          isLost
                              ? l10n.translate('enter_document_desc') // Add this key if missing or use similar
                              : l10n.translate('help_document_desc'),
                          style: TextStyle(
                            color: Colors.white.withValues(alpha: 0.9),
                            fontSize: 13,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),

            // 1. Photo Section
            _buildSectionHeader('${l10n.translate('document')} ${l10n.translate('photo')}', Icons.camera_alt_outlined),
            const SizedBox(height: 12),
            GestureDetector(
              onTap: () => _showImagePicker(),
              child: Container(
                height: 200,
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: AppColors.primary.withValues(alpha: 0.1)),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withValues(alpha: 0.05),
                      blurRadius: 10,
                      offset: const Offset(0, 4),
                    ),
                  ],
                ),
                child: _imageBytes != null
                    ? ClipRRect(
                        borderRadius: BorderRadius.circular(20),
                        child: Image.memory(
                          _imageBytes!,
                          fit: BoxFit.cover,
                          width: double.infinity,
                        ),
                      )
                    : Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.add_a_photo_outlined, size: 48, color: AppColors.primary.withValues(alpha: 0.5)),
                          const SizedBox(height: 12),
                          Text(
                            l10n.translate('click_upload'),
                            style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textSecondary),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'AI will extract details automatically',
                            style: TextStyle(color: Colors.grey[400], fontSize: 12),
                          ),
                        ],
                      ),
              ),
            ),
            if (_imageBytes != null) ...[
              const SizedBox(height: 12),
              Center(
                child: SizedBox(
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    onPressed: _isOcrLoading ? null : _runOCRAutoFill,
                    icon: _isOcrLoading
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                          )
                        : const Icon(Icons.auto_awesome, size: 18),
                    label: Text(_isOcrLoading ? 'Extracting Details with AI...' : 'AI Auto-fill Form'),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 12),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                  ),
                ),
              ),
            ],
            const SizedBox(height: 24),

            // 2. Document Details
            _buildSectionHeader('DOCUMENT DETAILS', Icons.badge_outlined),
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(16),
                side: BorderSide(color: Colors.grey[200]!),
              ),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    DropdownButtonFormField<String>(
                      initialValue: _selectedDocType,
                      decoration: const InputDecoration(
                        labelText: 'Type of Document',
                        prefixIcon: Icon(Icons.category_outlined),
                        border: UnderlineInputBorder(),
                      ),
                      items: _docTypes.map((dt) {
                        return DropdownMenuItem(
                          value: dt['value'],
                          child: Text(dt['label']!),
                        );
                      }).toList(),
                      onChanged: (val) {
                        if (val != null) setState(() => _selectedDocType = val);
                      },
                    ),
                    const SizedBox(height: 16),
                    TextFormField(
                      controller: _ownerNameController,
                      decoration: const InputDecoration(
                        labelText: 'Owner’s Full Name',
                        prefixIcon: Icon(Icons.person_outline),
                        border: UnderlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextFormField(
                      controller: _docNumberController,
                      decoration: const InputDecoration(
                        labelText: 'Document Number',
                        prefixIcon: Icon(Icons.numbers_outlined),
                        border: UnderlineInputBorder(),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 24),

            // 3. Location & Date
            _buildSectionHeader('OCCURRENCE', Icons.event_note_outlined),
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(16),
                side: BorderSide(color: Colors.grey[200]!),
              ),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    TextFormField(
                      controller: _locationController,
                      decoration: const InputDecoration(
                        labelText: 'Location',
                        prefixIcon: Icon(Icons.location_on_outlined),
                        border: UnderlineInputBorder(),
                      ),
                      validator: (val) =>
                          (val == null || val.isEmpty) ? 'Please enter location' : null,
                    ),
                    const SizedBox(height: 16),
                    TextFormField(
                      controller: _dateController,
                      decoration: const InputDecoration(
                        labelText: 'Date',
                        prefixIcon: Icon(Icons.calendar_today_outlined),
                        border: UnderlineInputBorder(),
                      ),
                      readOnly: true,
                      onTap: () async {
                        final picked = await showDatePicker(
                          context: context,
                          initialDate: DateTime.now(),
                          firstDate: DateTime(2000),
                          lastDate: DateTime.now(),
                        );
                        if (picked != null) {
                          setState(() {
                            _dateController.text =
                                "${picked.month.toString().padLeft(2, '0')}/${picked.day.toString().padLeft(2, '0')}/${picked.year}";
                          });
                        }
                      },
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 24),

            // 4. Contact & Description
            _buildSectionHeader('ADDITIONAL INFO', Icons.info_outline),
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(16),
                side: BorderSide(color: Colors.grey[200]!),
              ),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    TextFormField(
                      controller: _phoneController,
                      decoration: const InputDecoration(
                        labelText: 'Contact Phone Number',
                        prefixIcon: Icon(Icons.phone_outlined),
                        border: UnderlineInputBorder(),
                      ),
                      keyboardType: TextInputType.phone,
                    ),
                    const SizedBox(height: 16),
                    TextFormField(
                      controller: _descriptionController,
                      decoration: const InputDecoration(
                        labelText: 'Detailed Description',
                        prefixIcon: Icon(Icons.description_outlined),
                        border: UnderlineInputBorder(),
                        alignLabelWithHint: true,
                      ),
                      maxLines: 3,
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 40),

            // Submit button
            Container(
              height: 56,
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(16),
                boxShadow: [
                  BoxShadow(
                    color: (isLost ? AppColors.error : AppColors.success).withValues(alpha: 0.3),
                    blurRadius: 12,
                    offset: const Offset(0, 6),
                  ),
                ],
              ),
              child: ElevatedButton(
                onPressed: isLoading ? null : _submitForm,
                style: ElevatedButton.styleFrom(
                  backgroundColor: isLost ? AppColors.error : AppColors.success,
                  foregroundColor: Colors.white,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                  elevation: 0,
                ),
                child: isLoading
                    ? const CircularProgressIndicator(color: Colors.white)
                    : Text(
                        isLost ? 'SUBMIT LOST REPORT' : 'SUBMIT FOUND REPORT',
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, letterSpacing: 1),
                      ),
              ),
            ),
            const SizedBox(height: 40),
          ],
        ),
      ),
    );
  }

  Widget _buildSectionHeader(String title, IconData icon) {
    return Padding(
      padding: const EdgeInsets.only(left: 4, bottom: 8),
      child: Row(
        children: [
          Icon(icon, size: 18, color: AppColors.primary),
          const SizedBox(width: 8),
          Text(
            title,
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w800,
              color: AppColors.primary,
              letterSpacing: 1.2,
            ),
          ),
        ],
      ),
    );
  }

  void _showImagePicker() {
    showModalBottomSheet(
      context: context,
      builder: (ctx) => SafeArea(
        child: Wrap(
          children: [
            ListTile(
              leading: const Icon(Icons.photo_camera),
              title: const Text('Take Photo'),
              onTap: () {
                Navigator.pop(ctx);
                _takePhoto();
              },
            ),
            ListTile(
              leading: const Icon(Icons.photo_library),
              title: const Text('Choose from Gallery'),
              onTap: () {
                Navigator.pop(ctx);
                _pickImage();
              },
            ),
          ],
        ),
      ),
    );
  }
}
