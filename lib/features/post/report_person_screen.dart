import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:finder/features/post/post_controller.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/core/constants/bangladesh_data.dart';
import 'package:finder/core/localization/app_localizations.dart';

class ReportPersonScreen extends ConsumerStatefulWidget {
  final String type; // 'lost' or 'found'
  const ReportPersonScreen({super.key, required this.type});

  @override
  ConsumerState<ReportPersonScreen> createState() => _ReportPersonScreenState();
}

class _ReportPersonScreenState extends ConsumerState<ReportPersonScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _ageController = TextEditingController();
  final _dateController = TextEditingController();
  final _locationController = TextEditingController();
  final _phoneController = TextEditingController();
  final _descriptionController = TextEditingController();
  String? _selectedGender;
  String? _selectedDivision;
  String? _selectedDistrict;
  XFile? _imageFile;

  @override
  void dispose() {
    _nameController.dispose();
    _ageController.dispose();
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
    if (_formKey.currentState!.validate() && _selectedGender != null) {
      Uint8List? imageBytes;
      if (_imageFile != null) {
        imageBytes = await _imageFile!.readAsBytes();
      }

      await ref
          .read(postControllerProvider.notifier)
          .createPost(
            type: widget.type,
            name: _nameController.text.trim(),
            age: _ageController.text.trim(),
            gender: _selectedGender!,
            date: _dateController.text.trim(),
            location: _locationController.text.trim(),
            phone: _phoneController.text.trim(),
            description: _descriptionController.text.trim(),
            imageBytes: imageBytes,
          );

      final postState = ref.read(postControllerProvider);
      if (postState.hasError) {
        if (mounted) {
          ScaffoldMessenger.of(
            context,
          ).showSnackBar(SnackBar(content: Text(postState.error.toString())));
        }
      } else {
        if (mounted) {
          showDialog(
            context: context,
            barrierDismissible: false,
            builder: (context) => AlertDialog(
              title: Text(AppLocalizations.of(context)!.translate('success')),
              content: Text(
                AppLocalizations.of(context)!.translate('post_created'),
              ),
              actions: [
                TextButton(
                  onPressed: () {
                    Navigator.of(context).pop(); // Close dialog
                    Navigator.of(context).pop(); // Back to selection
                    Navigator.of(context).pop(); // Back to home
                  },
                  child: Text(AppLocalizations.of(context)!.translate('ok')),
                ),
              ],
            ),
          );
        }
      }
    } else if (_selectedGender == null) {
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Please select a gender')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final postState = ref.watch(postControllerProvider);
    final title = widget.type == 'lost'
        ? AppLocalizations.of(context)!.translate('report_lost')
        : AppLocalizations.of(context)!.translate('report_found');
    final dateLabel = widget.type == 'lost'
        ? '${AppLocalizations.of(context)!.translate('last_seen_date')} *'
        : '${AppLocalizations.of(context)!.translate('found_date')} *';

    return Scaffold(
      appBar: AppBar(title: Text(title), centerTitle: true),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24.0),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                InkWell(
                  onTap: _pickImage,
                  child: Container(
                    width: double.infinity,
                    height: 150,
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(12),
                      color: const Color(0xFFF1F3F5),
                    ),
                    child: _imageFile == null
                        ? Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              const Icon(
                                Icons.camera_alt_outlined,
                                size: 40,
                                color: AppColors.secondary,
                              ),
                              const SizedBox(height: 8),
                              Text(
                                AppLocalizations.of(
                                  context,
                                )!.translate('click_upload'),
                                style: const TextStyle(
                                  color: AppColors.textSecondary,
                                ),
                              ),
                            ],
                          )
                        : ClipRRect(
                            borderRadius: BorderRadius.circular(12),
                            child: FutureBuilder<Uint8List>(
                              future: _imageFile!.readAsBytes(),
                              builder: (context, snapshot) {
                                if (snapshot.hasData) {
                                  return Image.memory(
                                    snapshot.data!,
                                    fit: BoxFit.cover,
                                    width: double.infinity,
                                    height: 150,
                                  );
                                }
                                return const Center(
                                  child: CircularProgressIndicator(),
                                );
                              },
                            ),
                          ),
                  ),
                ),
                const SizedBox(height: 24),
                Text(
                  '${AppLocalizations.of(context)!.translate('full_name')} *',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: _nameController,
                  decoration: InputDecoration(
                    hintText: AppLocalizations.of(
                      context,
                    )!.translate('enter_name'),
                  ),
                  validator: (value) => value?.isEmpty ?? true
                      ? AppLocalizations.of(context)!.translate('enter_name')
                      : null,
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            AppLocalizations.of(context)!.translate('age'),
                            style: const TextStyle(fontWeight: FontWeight.bold),
                          ),
                          const SizedBox(height: 8),
                          TextFormField(
                            controller: _ageController,
                            keyboardType: TextInputType.number,
                            decoration: InputDecoration(
                              hintText: AppLocalizations.of(
                                context,
                              )!.translate('age'),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            AppLocalizations.of(context)!.translate('gender'),
                            style: const TextStyle(fontWeight: FontWeight.bold),
                          ),
                          const SizedBox(height: 8),
                          DropdownButtonFormField<String>(
                            initialValue: _selectedGender,
                            decoration: InputDecoration(
                              hintText: AppLocalizations.of(
                                context,
                              )!.translate('select_gender'),
                            ),
                            items: ['Male', 'Female', 'Other'].map((
                              String gender,
                            ) {
                              return DropdownMenuItem(
                                value: gender,
                                child: Text(
                                  AppLocalizations.of(
                                    context,
                                  )!.translate(gender.toLowerCase()),
                                ),
                              );
                            }).toList(),
                            onChanged: (val) =>
                                setState(() => _selectedGender = val),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Text(
                  dateLabel,
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: _dateController,
                  readOnly: true, // Prevent manual typing
                  onTap: () async {
                    final picked = await showDatePicker(
                      context: context,
                      initialDate: DateTime.now(),
                      firstDate: DateTime(2000),
                      lastDate: DateTime.now(),
                    );
                    if (picked != null) {
                      setState(() {
                        // Format: MM/dd/yyyy
                        _dateController.text =
                            "${picked.month.toString().padLeft(2, '0')}/${picked.day.toString().padLeft(2, '0')}/${picked.year}";
                      });
                    }
                  },
                  decoration: const InputDecoration(
                    hintText: 'mm/dd/yyyy',
                    suffixIcon: Icon(Icons.calendar_today_outlined),
                  ),
                  validator: (value) => value?.isEmpty ?? true
                      ? AppLocalizations.of(context)!.translate('enter_date')
                      : null,
                ),
                const SizedBox(height: 16),
                Text(
                  '${AppLocalizations.of(context)!.translate('location')} *',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _selectedDivision,
                        isExpanded: true,
                        decoration: InputDecoration(
                          hintText: AppLocalizations.of(
                            context,
                          )!.translate('division'),
                        ),
                        items: BangladeshData.getDivisions().map((
                          String division,
                        ) {
                          return DropdownMenuItem(
                            value: division,
                            child: Text(division),
                          );
                        }).toList(),
                        onChanged: (val) {
                          setState(() {
                            _selectedDivision = val;
                            _selectedDistrict = null; // Reset district
                            // Update location controller for backward compatibility / validation
                            _locationController.text = '';
                          });
                        },
                        validator: (value) => value == null
                            ? AppLocalizations.of(
                                context,
                              )!.translate('select_division')
                            : null,
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _selectedDistrict,
                        isExpanded: true,
                        decoration: InputDecoration(
                          hintText: AppLocalizations.of(
                            context,
                          )!.translate('district'),
                        ),
                        items: _selectedDivision != null
                            ? BangladeshData.getDistricts(
                                _selectedDivision!,
                              ).map((String district) {
                                return DropdownMenuItem(
                                  value: district,
                                  child: Text(district),
                                );
                              }).toList()
                            : [],
                        onChanged: _selectedDivision == null
                            ? null
                            : (val) {
                                setState(() {
                                  _selectedDistrict = val;
                                  if (_selectedDivision != null &&
                                      val != null) {
                                    _locationController.text =
                                        '$val, $_selectedDivision';
                                  }
                                });
                              },
                        validator: (value) => value == null
                            ? AppLocalizations.of(
                                context,
                              )!.translate('select_district')
                            : null,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Text(
                  '${AppLocalizations.of(context)!.translate('contact_phone')} *',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: _phoneController,
                  keyboardType: TextInputType.phone,
                  decoration: InputDecoration(
                    hintText: AppLocalizations.of(
                      context,
                    )!.translate('enter_phone'),
                  ),
                  validator: (value) => value?.isEmpty ?? true
                      ? AppLocalizations.of(context)!.translate('enter_phone')
                      : null,
                ),
                const SizedBox(height: 16),
                Text(
                  AppLocalizations.of(context)!.translate('description'),
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: _descriptionController,
                  maxLines: 3,
                  decoration: InputDecoration(
                    hintText: AppLocalizations.of(
                      context,
                    )!.translate('description'),
                  ),
                ),
                const SizedBox(height: 24),
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton(
                    onPressed: postState.isLoading ? null : _submit,
                    child: postState.isLoading
                        ? const CircularProgressIndicator(color: Colors.white)
                        : Text(
                            AppLocalizations.of(context)!.translate('post_now'),
                          ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
