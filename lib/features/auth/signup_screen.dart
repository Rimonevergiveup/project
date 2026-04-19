import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/features/auth/auth_controller.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/shared/widgets/gradient_button.dart';

class SignupScreen extends ConsumerStatefulWidget {
  const SignupScreen({super.key});

  @override
  ConsumerState<SignupScreen> createState() => _SignupScreenState();
}

class _SignupScreenState extends ConsumerState<SignupScreen>
    with SingleTickerProviderStateMixin {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _phoneController = TextEditingController();
  final _passwordController = TextEditingController();
  String? _selectedDistrict;
  late AnimationController _animationController;
  late Animation<double> _fadeAnimation;
  late Animation<Offset> _slideAnimation;

  @override
  void initState() {
    super.initState();
    _animationController = AnimationController(
      duration: const Duration(milliseconds: 800),
      vsync: this,
    );
    _fadeAnimation = CurvedAnimation(
      parent: _animationController,
      curve: Curves.easeIn,
    );
    _slideAnimation = Tween<Offset>(
      begin: const Offset(0, 0.1),
      end: Offset.zero,
    ).animate(CurvedAnimation(
      parent: _animationController,
      curve: Curves.easeOutCubic,
    ));
    _animationController.forward();
  }

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _phoneController.dispose();
    _passwordController.dispose();
    _animationController.dispose();
    super.dispose();
  }

  final List<String> _districts = [
    'Dhaka',
    'Rajshahi',
    'Chittagong',
    'Sylhet',
    'Khulna',
    'Barisal',
    'Rangpur',
    'Mymensingh',
  ];

  void _signUp() async {
    if (_formKey.currentState!.validate() && _selectedDistrict != null) {
      await ref.read(authControllerProvider.notifier).signUp(
            email: _emailController.text.trim(),
            password: _passwordController.text.trim(),
            fullName: _nameController.text.trim(),
            phoneNumber: _phoneController.text.trim(),
            district: _selectedDistrict!,
          );

      final authState = ref.read(authControllerProvider);
      if (authState.hasError) {
        if (mounted) {
          _showSnack(authState.error.toString(), isError: true);
          ref.read(authControllerProvider.notifier).clearError();
        }
      } else {
        if (mounted) {
          _showSnack('Account created! Please sign in.', isError: false);
          Navigator.of(context).pop();
        }
      }
    } else if (_selectedDistrict == null) {
      _showSnack('Please select a district', isError: true);
    }
  }

  void _showSnack(String message, {required bool isError}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Row(
          children: [
            Icon(
              isError ? Icons.error_outline : Icons.check_circle_outline,
              color: Colors.white,
            ),
            const SizedBox(width: 12),
            Expanded(child: Text(message)),
          ],
        ),
        behavior: SnackBarBehavior.floating,
        backgroundColor: isError ? AppColors.error : AppColors.success,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        margin: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final authState = ref.watch(authControllerProvider);
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_rounded),
          onPressed: () => Navigator.pop(context),
        ),
        title: const Text('Create Account'),
        centerTitle: true,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          physics: const BouncingScrollPhysics(),
          padding: const EdgeInsets.symmetric(horizontal: 24),
          child: FadeTransition(
            opacity: _fadeAnimation,
            child: SlideTransition(
              position: _slideAnimation,
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SizedBox(height: 12),

                    // Header illustration area
                    Center(
                      child: Container(
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: AppColors.primary.withValues(alpha: 0.08),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(
                          Icons.person_add_rounded,
                          size: 48,
                          color: AppColors.primary,
                        ),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Center(
                      child: Text(
                        'Join Finder Today',
                        style: TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.w800,
                          color: Theme.of(context).textTheme.bodyLarge?.color,
                        ),
                      ),
                    ),
                    Center(
                      child: Text(
                        'Start helping families find their loved ones',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontSize: 13,
                          color: AppColors.textSecondary,
                        ),
                      ),
                    ),

                    const SizedBox(height: 28),

                    // Name
                    _buildLabel('Full Name'),
                    const SizedBox(height: 6),
                    TextFormField(
                      controller: _nameController,
                      decoration: InputDecoration(
                        hintText: 'e.g., Rahim Ahmed',
                        prefixIcon: const Icon(Icons.person_outline_rounded,
                            color: AppColors.primary),
                      ),
                      validator: (value) =>
                          value?.isEmpty ?? true ? 'Enter your name' : null,
                    ),

                    const SizedBox(height: 16),

                    // Email
                    _buildLabel('Email'),
                    const SizedBox(height: 6),
                    TextFormField(
                      controller: _emailController,
                      keyboardType: TextInputType.emailAddress,
                      decoration: InputDecoration(
                        hintText: 'example@gmail.com',
                        prefixIcon: const Icon(Icons.mail_outline_rounded,
                            color: AppColors.primary),
                      ),
                      validator: (value) =>
                          value?.isEmpty ?? true ? 'Enter email' : null,
                    ),

                    const SizedBox(height: 16),

                    // Phone
                    _buildLabel('Phone Number'),
                    const SizedBox(height: 6),
                    TextFormField(
                      controller: _phoneController,
                      keyboardType: TextInputType.phone,
                      decoration: InputDecoration(
                        hintText: '017XXXXXXXX',
                        prefixIcon: const Icon(Icons.phone_outlined,
                            color: AppColors.primary),
                      ),
                      validator: (value) =>
                          value?.isEmpty ?? true ? 'Enter phone number' : null,
                    ),

                    const SizedBox(height: 16),

                    // Password
                    _buildLabel('Password'),
                    const SizedBox(height: 6),
                    TextFormField(
                      controller: _passwordController,
                      obscureText: true,
                      decoration: InputDecoration(
                        hintText: 'Min 6 characters',
                        prefixIcon: const Icon(Icons.lock_outline_rounded,
                            color: AppColors.primary),
                      ),
                      validator: (value) =>
                          (value?.length ?? 0) < 6 ? 'Password too short' : null,
                    ),

                    const SizedBox(height: 16),

                    // District
                    _buildLabel('District'),
                    const SizedBox(height: 6),
                    Container(
                      decoration: BoxDecoration(
                        color: isDark ? const Color(0xFF2A2D2E) : Colors.white,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(
                          color: _selectedDistrict != null
                              ? AppColors.primary
                              : (isDark
                                  ? Colors.grey[800]!
                                  : AppColors.border),
                          width: _selectedDistrict != null ? 2 : 1,
                        ),
                      ),
                      padding: const EdgeInsets.symmetric(horizontal: 12),
                      child: DropdownButtonFormField<String>(
                        initialValue: _selectedDistrict,
                        decoration: const InputDecoration(
                          hintText: 'Select District',
                          border: InputBorder.none,
                          prefixIcon: Icon(Icons.location_on_outlined,
                              color: AppColors.primary),
                        ),
                        items: _districts.map((String district) {
                          return DropdownMenuItem<String>(
                            value: district,
                            child: Text(district),
                          );
                        }).toList(),
                        onChanged: (value) {
                          setState(() => _selectedDistrict = value);
                        },
                      ),
                    ),

                    const SizedBox(height: 28),

                    // Sign Up Button
                    GradientButton(
                      text: 'Create Account',
                      onPressed:
                          authState.isLoading ? null : _signUp,
                      isLoading: authState.isLoading,
                      icon: Icons.how_to_reg_rounded,
                    ),

                    const SizedBox(height: 20),

                    // Terms hint
                    Center(
                      child: Text(
                        'By signing up, you agree to help find missing people responsibly.',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          color: AppColors.textTertiary,
                          fontSize: 11,
                        ),
                      ),
                    ),

                    const SizedBox(height: 30),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildLabel(String text) {
    return Text(
      text,
      style: const TextStyle(
        fontWeight: FontWeight.w600,
        fontSize: 14,
        color: AppColors.textPrimary,
      ),
    );
  }
}
